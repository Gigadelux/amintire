from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from data.repository.numpy_vector_repository import NumpyVectorRepository
from data.repository.vector_repository import (
    VectorRepository,
    VectorStore,
    create_vector_repository,
    milvus_lite_available,
)
from tests.conftest import FakeEmbedder


@pytest.fixture(params=["milvus", "numpy"])
def vector_repo_factory(
    request: pytest.FixtureRequest,
) -> Callable[[Path, int | None], VectorStore]:
    if request.param == "milvus":
        if not milvus_lite_available():
            pytest.skip("milvus_lite is not available on this platform")
        return lambda db, dim=None: VectorRepository(db, dim=dim)
    return lambda db, dim=None: NumpyVectorRepository(db, dim=dim)


def test_vector_repository_upsert_search_delete(
    tmp_path: Path,
    fake_embedder: FakeEmbedder,
    vector_repo_factory: Callable[[Path, int | None], VectorStore],
) -> None:
    db = tmp_path / "memory.db"
    repo = vector_repo_factory(db, fake_embedder.dim)
    try:
        texts = [
            "Kubernetes deployment rollout and pod readiness probes",
            "PostgreSQL vacuum tuning and index maintenance",
        ]
        vecs = fake_embedder.embed(texts)
        repo.upsert_chunks(
            [
                {
                    "id": "chunk-1",
                    "vector": vecs[0],
                    "path": "ops/k8s.md",
                    "heading": "Ops > Kubernetes",
                    "text": texts[0],
                    "file_hash": "hash-k8s",
                },
                {
                    "id": "chunk-2",
                    "vector": vecs[1],
                    "path": "db/postgres.md",
                    "heading": "DB > Postgres",
                    "text": texts[1],
                    "file_hash": "hash-pg",
                },
            ]
        )

        assert repo.count() == 2
        assert repo.file_hashes() == {
            "ops/k8s.md": "hash-k8s",
            "db/postgres.md": "hash-pg",
        }

        q_vec = fake_embedder.query_embed(["kubernetes pod rollout"])[0]
        hits = repo.search(q_vec, limit=5)
        assert len(hits) == 2
        assert hits[0]["path"] == "ops/k8s.md"
        assert hits[0]["heading"] == "Ops > Kubernetes"
        assert hits[0]["score"] > hits[1]["score"]

        filtered = repo.search(q_vec, limit=5, path_prefix="db/")
        assert len(filtered) == 1
        assert filtered[0]["path"] == "db/postgres.md"

        repo.delete_by_path("ops/k8s.md")
        assert repo.count() == 1
        assert repo.file_hashes() == {"db/postgres.md": "hash-pg"}
    finally:
        repo.close()


def test_reopen_existing_db_is_searchable(
    tmp_path: Path,
    vector_repo_factory: Callable[[Path, int | None], VectorStore],
) -> None:
    """Regression: a re-opened db (Milvus Lite or NumPy) must be searchable."""
    db = tmp_path / "memory.db"
    repo = vector_repo_factory(db, 4)
    repo.upsert_chunks(
        [
            {
                "id": "x",
                "vector": [1.0, 0, 0, 0],
                "path": "a.md",
                "heading": "",
                "text": "t",
                "file_hash": "h",
            }
        ]
    )
    repo.close()

    reopened = vector_repo_factory(db, None)
    try:
        hits = reopened.search([1.0, 0, 0, 0], limit=3, path_prefix=None)
        assert [h["path"] for h in hits] == ["a.md"]
        assert hits[0]["score"] == pytest.approx(1.0, abs=1e-5)
    finally:
        reopened.close()


def test_numpy_persistence_files_and_upsert_overwrite(tmp_path: Path) -> None:
    db = tmp_path / ".amintire" / "memory.db"
    repo = NumpyVectorRepository(db, dim=2)
    try:
        repo.upsert_chunks(
            [
                {
                    "id": "c1",
                    "vector": [3.0, 4.0],
                    "path": "a.md",
                    "heading": "A",
                    "text": "first",
                    "file_hash": "h1",
                },
                {
                    "id": "c2",
                    "vector": [0.0, 5.0],
                    "path": "b.md",
                    "heading": "B",
                    "text": "second",
                    "file_hash": "h2",
                },
            ]
        )
        assert (tmp_path / ".amintire" / "vectors.npz").is_file()
        assert (tmp_path / ".amintire" / "vectors.json").is_file()

        hits = repo.search([3.0, 4.0], limit=2)
        assert [h["path"] for h in hits] == ["a.md", "b.md"]
        assert hits[0]["score"] == pytest.approx(1.0, abs=1e-5)
        assert hits[1]["score"] == pytest.approx(0.8, abs=1e-5)

        # Upsert existing chunk ID replaces metadata and vector in place.
        repo.upsert_chunks(
            [
                {
                    "id": "c1",
                    "vector": [5.0, 0.0],
                    "path": "a.md",
                    "heading": "A2",
                    "text": "updated",
                    "file_hash": "h1b",
                }
            ]
        )
        assert repo.count() == 2
        hits = repo.search([1.0, 0.0], limit=1)
        assert hits[0]["path"] == "a.md"
        assert hits[0]["text"] == "updated"
        assert hits[0]["score"] == pytest.approx(1.0, abs=1e-5)
    finally:
        repo.close()


def test_create_vector_repository_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = tmp_path / "memory.db"
    monkeypatch.setenv("AMINTIRE_VECTOR_BACKEND", "numpy")
    repo = create_vector_repository(db)
    try:
        assert isinstance(repo, NumpyVectorRepository)
    finally:
        repo.close()

    monkeypatch.delenv("AMINTIRE_VECTOR_BACKEND", raising=False)
    monkeypatch.setattr("data.repository.vector_repository.sys.platform", "win32")
    win_repo = create_vector_repository(db)
    try:
        assert isinstance(win_repo, NumpyVectorRepository)
    finally:
        win_repo.close()
