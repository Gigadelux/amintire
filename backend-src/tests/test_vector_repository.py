from __future__ import annotations

from pathlib import Path

from data.repository.vector_repository import VectorRepository
from tests.conftest import FakeEmbedder


def test_vector_repository_upsert_search_delete(
    tmp_path: Path, fake_embedder: FakeEmbedder
) -> None:
    db = tmp_path / "memory.db"
    repo = VectorRepository(db, dim=fake_embedder.dim)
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


def test_reopen_existing_db_is_searchable(tmp_path) -> None:
    """Regression: a re-opened Milvus Lite db starts 'released' and must be loaded."""
    from data.repository.vector_repository import VectorRepository

    db = tmp_path / "memory.db"
    repo = VectorRepository(db, dim=4)
    repo.upsert_chunks([{"id": "x", "vector": [1.0, 0, 0, 0], "path": "a.md", "heading": "", "text": "t", "file_hash": "h"}])
    repo.close()

    reopened = VectorRepository(db, dim=None)
    hits = reopened.search([1.0, 0, 0, 0], limit=3, path_prefix=None)
    assert [h["path"] for h in hits] == ["a.md"]
    reopened.close()
