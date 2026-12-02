from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from core.config import Settings
from data.repository.fs_repository import FsRepository
from data.repository.qmd_repository import QmdRepository
from data.repository.vector_repository import create_vector_repository
from services.indexing_service import IndexingService
from services.search_service import SearchService, rrf
from tests.conftest import FakeEmbedder


class _UnavailableQmd:
    def available(self) -> bool:
        return False

    def ensure_collection(self) -> bool:
        return False

    def update(self) -> bool:
        return False

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        return []


class _FakeQmd:
    def __init__(self, hits: list[dict[str, Any]]) -> None:
        self._hits = hits

    def available(self) -> bool:
        return True

    def ensure_collection(self) -> bool:
        return True

    def update(self) -> bool:
        return True

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        return self._hits[:limit]


def test_rrf_pure_fusion() -> None:
    scores = rrf([["a", "b", "c"], ["b", "d", "a"]], k=60)
    assert pytest.approx(scores["b"]) == 1 / 62 + 1 / 61
    assert pytest.approx(scores["a"]) == 1 / 61 + 1 / 63
    assert pytest.approx(scores["c"]) == 1 / 63
    assert pytest.approx(scores["d"]) == 1 / 62
    assert scores["b"] > scores["a"] > scores["d"] > scores["c"]
    assert rrf([]) == {}


def test_qmd_path_and_snippet_parsing(tmp_vault: Path) -> None:
    qmd = QmdRepository(tmp_vault, index_name="amintire", collection="amintire-abc1234567")
    uri = "qmd://amintire-abc1234567/agent1/deploy.md?index=amintire"
    assert qmd._extract_path(uri) == "agent1/deploy.md"
    snippet = "@@ -1,3 @@ (0 before, 1 after)\n# Deploy\nRun kubectl apply."
    assert qmd._clean_snippet(snippet) == "# Deploy\nRun kubectl apply."


def test_search_service_without_qmd(
    tmp_vault: Path,
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    fs = FsRepository(tmp_vault)
    fs.create("ops/deploy.md", "# Deploy\nKubernetes helm release pipeline steps.")
    fs.create("research/ml.md", "# ML\nTransformer attention scaling laws notes.")

    vector_repo = create_vector_repository(tmp_vault / ".amintire" / "memory.db")
    try:
        qmd = _UnavailableQmd()
        indexing = IndexingService(
            vault=tmp_vault,
            vector_repo=vector_repo,
            qmd_repo=qmd,  # type: ignore[arg-type]
            settings=Settings(),
            embedder_factory=fake_embedder_factory,
        )
        indexing.reindex_all()

        svc = SearchService(indexing, vector_repo, qmd)  # type: ignore[arg-type]
        resp = svc.search("kubernetes helm release", limit=5)
        assert resp.engines == {"bm25": False, "vector": True}
        assert resp.hits
        assert resp.hits[0].path == "ops/deploy.md"
        assert resp.hits[0].sources == ["vector"]

        scoped = svc.search("kubernetes helm release", limit=5, folder="research")
        assert all(h.path.startswith("research/") for h in scoped.hits)

        empty = svc.search("   ")
        assert empty.hits == []
    finally:
        vector_repo.close()


def test_search_service_fuses_qmd_and_vector(
    tmp_vault: Path,
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    fs = FsRepository(tmp_vault)
    fs.create("ops/deploy.md", "# Deploy\nKubernetes cluster rollout guide.")
    fs.create("ops/alerts.md", "# Alerts\nPagerDuty escalation policy details.")
    fs.create("dev/style.md", "# Style\nPython typing and lint rules.")

    vector_repo = create_vector_repository(tmp_vault / ".amintire" / "memory.db")
    try:
        fake_qmd = _FakeQmd(
            hits=[
                {
                    "path": "ops/deploy.md",
                    "title": "Deploy",
                    "snippet": "Kubernetes cluster rollout guide.",
                    "rank": 1,
                },
                {
                    "path": "dev/style.md",
                    "title": "Style",
                    "snippet": "Python typing and lint rules.",
                    "rank": 2,
                },
            ]
        )
        indexing = IndexingService(
            vault=tmp_vault,
            vector_repo=vector_repo,
            qmd_repo=fake_qmd,  # type: ignore[arg-type]
            settings=Settings(),
            embedder_factory=fake_embedder_factory,
        )
        indexing.reindex_all()

        svc = SearchService(indexing, vector_repo, fake_qmd)  # type: ignore[arg-type]
        resp = svc.search("kubernetes rollout", limit=5)
        assert resp.engines == {"bm25": True, "vector": True}
        assert resp.hits[0].path == "ops/deploy.md"
        assert set(resp.hits[0].sources) == {"bm25", "vector"}

        folder_resp = svc.search("kubernetes rollout", limit=5, folder="dev")
        assert all(h.path.startswith("dev/") for h in folder_resp.hits)
    finally:
        vector_repo.close()


class _StubIndexing:
    def embed_query(self, q: str) -> list[float]:
        return [1.0, 0.0]

    def embedder_available(self) -> bool:
        return True


class _StubVectors:
    def __init__(self, chunks: list[dict[str, Any]]) -> None:
        self._chunks = chunks

    def search(self, vector: Any, limit: int, path_prefix: str | None = None) -> list[dict[str, Any]]:
        return self._chunks


def test_vector_hits_below_cutoff_are_dropped() -> None:
    from services.search_service import SearchService

    chunks = [
        {"path": "a.md", "heading": "A", "text": "a", "score": 0.72},
        {"path": "b.md", "heading": "B", "text": "b", "score": 0.68},  # within window
        {"path": "c.md", "heading": "C", "text": "c", "score": 0.60},  # too far from best
        {"path": "d.md", "heading": "D", "text": "d", "score": 0.40},  # below floor
    ]
    svc = SearchService(_StubIndexing(), _StubVectors(chunks), _UnavailableQmd())  # type: ignore[arg-type]
    paths = [h.path for h in svc.search("anything").hits]
    assert paths == ["a.md", "b.md"]
