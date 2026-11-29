from __future__ import annotations

from services.indexing_service import chunk_markdown


def test_chunk_markdown_preserves_heading_hierarchy() -> None:
    doc = (
        "# Architecture\n"
        "High level overview.\n\n"
        "## Storage\n"
        "Notes live on disk.\n\n"
        "### Vectors\n"
        "Embeddings are stored in Milvus Lite.\n"
    )
    chunks = chunk_markdown("agent/arch.md", doc, chunk_size=800, chunk_overlap=120)
    assert len(chunks) == 3

    headings = [c["heading"] for c in chunks]
    assert headings == [
        "Architecture",
        "Architecture > Storage",
        "Architecture > Storage > Vectors",
    ]
    assert all(c["path"] == "agent/arch.md" for c in chunks)
    assert len({c["file_hash"] for c in chunks}) == 1
    assert len({c["id"] for c in chunks}) == 3


def test_chunk_markdown_splits_long_section() -> None:
    body = " ".join(f"token{i}" for i in range(400))
    doc = f"# Long Section\n\n{body}"
    chunks = chunk_markdown("long.md", doc, chunk_size=200, chunk_overlap=40)
    assert len(chunks) > 1
    assert all(c["heading"] == "Long Section" for c in chunks)
    assert all(len(c["text"]) <= 220 for c in chunks)


def test_chunk_markdown_empty_input() -> None:
    assert chunk_markdown("empty.md", "") == []
    assert chunk_markdown("blank.md", "   \n\t\n  ") == []
