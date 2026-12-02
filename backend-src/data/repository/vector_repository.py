from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

from core.logging import get_logger

logger = get_logger(__name__)

COLLECTION_NAME = "chunks"
_MAX_ID_BYTES = 128
_MAX_PATH_BYTES = 1024
_MAX_HEADING_BYTES = 1024
_MAX_TEXT_BYTES = 8192
_MAX_HASH_BYTES = 64


class VectorStore(Protocol):
    """Common interface implemented by Milvus and NumPy vector repositories."""

    db_path: Path

    def upsert_chunks(self, chunks: list[dict[str, Any]]) -> None: ...
    def delete_by_path(self, path: str) -> None: ...
    def file_hashes(self) -> dict[str, str]: ...
    def search(
        self,
        vector: Sequence[float],
        limit: int = 10,
        path_prefix: str | None = None,
    ) -> list[dict[str, Any]]: ...
    def count(self) -> int: ...
    def close(self) -> None: ...


def milvus_lite_available() -> bool:
    """Return True when pymilvus and milvus_lite can be imported."""
    try:
        import milvus_lite  # noqa: F401
        import pymilvus  # noqa: F401

        return True
    except Exception:
        try:
            import pymilvus.milvus_lite  # type: ignore[import-not-found]  # noqa: F401

            return True
        except Exception:
            return False


def create_vector_repository(db_path: Path, dim: int | None = None) -> VectorStore:
    """Instantiate the best available vector store for the current platform.

    Set ``AMINTIRE_VECTOR_BACKEND=numpy|milvus`` to force a specific backend.
    Otherwise uses Milvus Lite when importable on non-Windows platforms and
    falls back to ``NumpyVectorRepository``.
    """
    forced = os.environ.get("AMINTIRE_VECTOR_BACKEND", "").strip().lower()
    if forced == "numpy":
        from data.repository.numpy_vector_repository import NumpyVectorRepository

        return NumpyVectorRepository(db_path, dim=dim)
    if forced == "milvus":
        return VectorRepository(db_path, dim=dim)
    if forced:
        logger.warning(
            "Unknown AMINTIRE_VECTOR_BACKEND=%r; falling back to auto-detection",
            forced,
        )

    if sys.platform != "win32" and milvus_lite_available():
        return VectorRepository(db_path, dim=dim)

    from data.repository.numpy_vector_repository import NumpyVectorRepository

    return NumpyVectorRepository(db_path, dim=dim)


def _escape_filter(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _truncate_utf8(value: str, max_bytes: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


class VectorRepository:
    """Milvus Lite vector store for chunk embeddings."""

    def __init__(self, db_path: Path, dim: int | None = None) -> None:
        from pymilvus import MilvusClient

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._dim = dim
        self._closed = False
        self._client = MilvusClient(str(self.db_path))
        # Re-opening an existing db leaves the collection "released"; it must be
        # loaded into memory before search/query work.
        if self._has_collection():
            self._client.load_collection(COLLECTION_NAME)
        if dim is not None:
            self._ensure_collection(dim)

    def _has_collection(self) -> bool:
        if self._closed:
            return False
        return bool(self._client.has_collection(COLLECTION_NAME))

    def _ensure_collection(self, dim: int) -> None:
        if self._has_collection():
            self._dim = dim
            return

        from pymilvus import DataType

        schema = self._client.create_schema(auto_id=False, enable_dynamic_field=False)
        schema.add_field(
            field_name="id",
            datatype=DataType.VARCHAR,
            is_primary=True,
            max_length=_MAX_ID_BYTES,
        )
        schema.add_field(
            field_name="vector",
            datatype=DataType.FLOAT_VECTOR,
            dim=dim,
        )
        schema.add_field(
            field_name="path",
            datatype=DataType.VARCHAR,
            max_length=_MAX_PATH_BYTES,
        )
        schema.add_field(
            field_name="heading",
            datatype=DataType.VARCHAR,
            max_length=_MAX_HEADING_BYTES,
        )
        schema.add_field(
            field_name="text",
            datatype=DataType.VARCHAR,
            max_length=_MAX_TEXT_BYTES,
        )
        schema.add_field(
            field_name="file_hash",
            datatype=DataType.VARCHAR,
            max_length=_MAX_HASH_BYTES,
        )

        index_params = self._client.prepare_index_params()
        index_params.add_index(
            field_name="vector",
            index_type="AUTOINDEX",
            metric_type="COSINE",
        )

        self._client.create_collection(
            collection_name=COLLECTION_NAME,
            schema=schema,
            index_params=index_params,
        )
        self._dim = dim

    def upsert_chunks(self, chunks: list[dict[str, Any]]) -> None:
        if not chunks or self._closed:
            return

        first_vec = chunks[0]["vector"]
        self._ensure_collection(len(first_vec))

        rows = [
            {
                "id": _truncate_utf8(str(chunk["id"]), _MAX_ID_BYTES),
                "vector": [float(x) for x in chunk["vector"]],
                "path": _truncate_utf8(str(chunk["path"]), _MAX_PATH_BYTES),
                "heading": _truncate_utf8(str(chunk.get("heading", "")), _MAX_HEADING_BYTES),
                "text": _truncate_utf8(str(chunk.get("text", "")), _MAX_TEXT_BYTES),
                "file_hash": _truncate_utf8(str(chunk.get("file_hash", "")), _MAX_HASH_BYTES),
            }
            for chunk in chunks
        ]
        self._client.upsert(collection_name=COLLECTION_NAME, data=rows)

    def delete_by_path(self, path: str) -> None:
        if not self._has_collection():
            return
        escaped = _escape_filter(path)
        self._client.delete(
            collection_name=COLLECTION_NAME,
            filter=f'path == "{escaped}"',
        )

    def file_hashes(self) -> dict[str, str]:
        if not self._has_collection():
            return {}
        rows = self._client.query(
            collection_name=COLLECTION_NAME,
            filter='id != ""',
            output_fields=["path", "file_hash"],
            limit=16384,
        )
        hashes: dict[str, str] = {}
        for row in rows:
            p = row.get("path")
            h = row.get("file_hash")
            if isinstance(p, str) and isinstance(h, str):
                hashes[p] = h
        return hashes

    def search(
        self,
        vector: Sequence[float],
        limit: int = 10,
        path_prefix: str | None = None,
    ) -> list[dict[str, Any]]:
        if not self._has_collection() or limit <= 0:
            return []

        kwargs: dict[str, Any] = {
            "collection_name": COLLECTION_NAME,
            "data": [[float(x) for x in vector]],
            "limit": limit,
            "output_fields": ["path", "heading", "text"],
            "search_params": {"metric_type": "COSINE"},
        }
        if path_prefix:
            escaped = _escape_filter(path_prefix)
            kwargs["filter"] = f'path like "{escaped}%"'

        results = self._client.search(**kwargs)
        if not results:
            return []

        hits: list[dict[str, Any]] = []
        for item in results[0]:
            entity = item.get("entity", {})
            hits.append(
                {
                    "path": str(entity.get("path", "")),
                    "heading": str(entity.get("heading", "")),
                    "text": str(entity.get("text", "")),
                    "score": float(item.get("distance", 0.0)),
                }
            )
        return hits

    def count(self) -> int:
        if not self._has_collection():
            return 0
        try:
            rows = self._client.query(
                collection_name=COLLECTION_NAME,
                filter='id != ""',
                output_fields=["count(*)"],
            )
            if rows and "count(*)" in rows[0]:
                return int(rows[0]["count(*)"])
        except Exception as exc:
            logger.debug("count(*) query fallback: %s", exc)
        stats = self._client.get_collection_stats(COLLECTION_NAME)
        return int(stats.get("row_count", 0))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._client.close()
        except Exception as exc:
            logger.warning("Error closing MilvusClient: %s", exc)
