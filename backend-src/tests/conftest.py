from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class FakeEmbedder:
    """Deterministic 64-dim hash-bag-of-words embedder for offline tests."""

    dim: int = 64

    def _encode_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _TOKEN_RE.findall(text.lower())
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = digest[0] % self.dim
            sign = 1.0 if (digest[1] % 2 == 0) else -1.0
            vec[bucket] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            vec[0] = 1.0
            return vec
        return [v / norm for v in vec]

    def embed(self, texts: Iterable[str]) -> list[list[float]]:
        return [self._encode_one(text) for text in texts]

    def query_embed(self, queries: Iterable[str]) -> list[list[float]]:
        return [self._encode_one(query) for query in queries]


@pytest.fixture(autouse=True)
def isolated_state_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    state_dir = tmp_path / "amintire-state"
    monkeypatch.setenv("AMINTIRE_STATE_DIR", str(state_dir))
    # Never let tests move files into the developer's real ~/.Trash.
    trash = tmp_path / "trash"
    trash.mkdir()
    monkeypatch.setenv("AMINTIRE_TRASH_DIR", str(trash))
    return state_dir


@pytest.fixture()
def fake_embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture()
def fake_embedder_factory() -> Callable[[], FakeEmbedder]:
    def _factory() -> FakeEmbedder:
        return FakeEmbedder()

    return _factory


@pytest.fixture()
def tmp_vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    vault.mkdir()
    return vault
