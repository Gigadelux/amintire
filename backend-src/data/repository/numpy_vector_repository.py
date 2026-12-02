from __future__ import annotations

import json
import os
import tempfile
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from core.logging import get_logger

logger = get_logger(__name__)

_MAX_ID_BYTES = 128
_MAX_PATH_BYTES = 1024
_MAX_HEADING_BYTES = 1024
_MAX_TEXT_BYTES = 8192
_MAX_HASH_BYTES = 64


def _truncate_utf8(value: str, max_bytes: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def _normalize_matrix(matrix: np.ndarray) -> np.ndarray:
    arr = np.asarray(matrix, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    safe_norms = np.where(norms > 0.0, norms, 1.0)
    return np.ascontiguousarray(arr / safe_norms, dtype=np.float32)


def _normalize_vector(vector: Sequence[float]) -> np.ndarray:
    arr = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr


class NumpyVectorRepository:
    """In-memory NumPy brute-force cosine vector store with atomic disk persistence.

    Drop-in fallback for Milvus Lite (used on Windows or whenever milvus_lite is
    unavailable). Stores embeddings in ``vectors.npz`` and row metadata in
    ``vectors.json`` next to ``db_path``.
    """

    def __init__(self, db_path: Path, dim: int | None = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._vectors_path = self.db_path.parent / "vectors.npz"
        self._meta_path = self.db_path.parent / "vectors.json"
        self._dim = dim
        self._closed = False
        self._lock = threading.Lock()
        self._rows: list[dict[str, str]] = []
        self._id_to_index: dict[str, int] = {}
        self._matrix: np.ndarray | None = None
        self._load()

    def _load(self) -> None:
        if not self._meta_path.is_file() or not self._vectors_path.is_file():
            return
        try:
            meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
            if not isinstance(meta, dict):
                return
            raw_rows = meta.get("rows", [])
            if not isinstance(raw_rows, list):
                return
            with np.load(self._vectors_path) as data:
                if "vectors" not in data:
                    return
                vectors = np.array(data["vectors"], dtype=np.float32, copy=True)
        except Exception as exc:
            logger.warning(
                "Failed to load NumPy vector store from %s: %s",
                self.db_path.parent,
                exc,
            )
            return

        if len(raw_rows) == 0:
            saved_dim = meta.get("dim")
            if self._dim is None and isinstance(saved_dim, int) and saved_dim > 0:
                self._dim = saved_dim
            return

        if vectors.ndim != 2 or vectors.shape[0] != len(raw_rows):
            logger.warning(
                "Vector store shape mismatch in %s (%d rows vs %s); starting empty",
                self.db_path.parent,
                len(raw_rows),
                vectors.shape,
            )
            return

        rows: list[dict[str, str]] = []
        id_to_index: dict[str, int] = {}
        for idx, item in enumerate(raw_rows):
            if not isinstance(item, dict) or "id" not in item or "path" not in item:
                logger.warning(
                    "Malformed metadata row %d in %s; starting empty",
                    idx,
                    self._meta_path,
                )
                return
            row = {
                "id": str(item["id"]),
                "path": str(item["path"]),
                "heading": str(item.get("heading", "")),
                "text": str(item.get("text", "")),
                "file_hash": str(item.get("file_hash", "")),
            }
            id_to_index[row["id"]] = idx
            rows.append(row)

        self._rows = rows
        self._id_to_index = id_to_index
        self._matrix = _normalize_matrix(vectors)
        self._dim = int(self._matrix.shape[1])

    def _persist_locked(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        matrix_to_save = (
            self._matrix
            if self._matrix is not None
            else np.empty((0, self._dim or 0), dtype=np.float32)
        )
        meta_payload = json.dumps(
            {"version": 1, "dim": self._dim, "rows": self._rows},
            ensure_ascii=False,
        )

        tmp_npz: str | None = None
        tmp_json: str | None = None
        try:
            fd_npz, tmp_npz = tempfile.mkstemp(
                dir=self.db_path.parent, prefix=".vectors-", suffix=".npz.tmp"
            )
            with os.fdopen(fd_npz, "wb") as fh_npz:
                np.savez(fh_npz, vectors=matrix_to_save)

            fd_json, tmp_json = tempfile.mkstemp(
                dir=self.db_path.parent, prefix=".vectors-", suffix=".json.tmp"
            )
            with os.fdopen(fd_json, "w", encoding="utf-8") as fh_json:
                fh_json.write(meta_payload)

            os.replace(tmp_npz, self._vectors_path)
            tmp_npz = None
            os.replace(tmp_json, self._meta_path)
            tmp_json = None
        except BaseException:
            for leftover in (tmp_npz, tmp_json):
                if leftover and os.path.exists(leftover):
                    try:
                        os.unlink(leftover)
                    except OSError:
                        pass
            raise

    def upsert_chunks(self, chunks: list[dict[str, Any]]) -> None:
        if not chunks:
            return
        with self._lock:
            if self._closed:
                return

            deduped: dict[str, tuple[dict[str, str], np.ndarray]] = {}
            for chunk in chunks:
                vec = _normalize_vector(chunk["vector"])
                vec_dim = int(vec.shape[0])
                if self._dim is None:
                    self._dim = vec_dim
                elif vec_dim != self._dim:
                    raise ValueError(
                        f"Vector dimension mismatch: expected {self._dim}, got {vec_dim}"
                    )
                chunk_id = _truncate_utf8(str(chunk["id"]), _MAX_ID_BYTES)
                row = {
                    "id": chunk_id,
                    "path": _truncate_utf8(str(chunk["path"]), _MAX_PATH_BYTES),
                    "heading": _truncate_utf8(
                        str(chunk.get("heading", "")), _MAX_HEADING_BYTES
                    ),
                    "text": _truncate_utf8(str(chunk.get("text", "")), _MAX_TEXT_BYTES),
                    "file_hash": _truncate_utf8(
                        str(chunk.get("file_hash", "")), _MAX_HASH_BYTES
                    ),
                }
                deduped[chunk_id] = (row, vec)

            new_rows: list[dict[str, str]] = []
            new_vecs: list[np.ndarray] = []

            for chunk_id, (row, vec) in deduped.items():
                existing_idx = self._id_to_index.get(chunk_id)
                if existing_idx is not None and self._matrix is not None:
                    self._rows[existing_idx] = row
                    self._matrix[existing_idx] = vec
                else:
                    new_rows.append(row)
                    new_vecs.append(vec)

            if new_rows:
                base_idx = len(self._rows)
                for offset, row in enumerate(new_rows):
                    self._id_to_index[row["id"]] = base_idx + offset
                self._rows.extend(new_rows)
                stacked = np.stack(new_vecs, axis=0).astype(np.float32, copy=False)
                if self._matrix is None:
                    self._matrix = np.ascontiguousarray(stacked, dtype=np.float32)
                else:
                    self._matrix = np.ascontiguousarray(
                        np.vstack([self._matrix, stacked]), dtype=np.float32
                    )

            self._persist_locked()

    def delete_by_path(self, path: str) -> None:
        with self._lock:
            if self._closed or not self._rows:
                return
            keep = [idx for idx, row in enumerate(self._rows) if row["path"] != path]
            if len(keep) == len(self._rows):
                return
            self._rows = [self._rows[idx] for idx in keep]
            self._id_to_index = {row["id"]: idx for idx, row in enumerate(self._rows)}
            if keep and self._matrix is not None:
                self._matrix = np.ascontiguousarray(
                    self._matrix[keep], dtype=np.float32
                )
            else:
                self._matrix = None
            self._persist_locked()

    def file_hashes(self) -> dict[str, str]:
        with self._lock:
            if self._closed or not self._rows:
                return {}
            return {row["path"]: row["file_hash"] for row in self._rows}

    def search(
        self,
        vector: Sequence[float],
        limit: int = 10,
        path_prefix: str | None = None,
    ) -> list[dict[str, Any]]:
        if limit <= 0:
            return []
        with self._lock:
            if self._closed or not self._rows or self._matrix is None:
                return []

            q = _normalize_vector(vector)
            if q.shape[0] != self._matrix.shape[1]:
                raise ValueError(
                    f"Query vector dimension mismatch: expected {self._matrix.shape[1]}, got {q.shape[0]}"
                )

            if path_prefix:
                indices = [
                    idx
                    for idx, row in enumerate(self._rows)
                    if row["path"].startswith(path_prefix)
                ]
                if not indices:
                    return []
                scores = self._matrix[indices] @ q
                order = np.argsort(-scores, kind="stable")[:limit]
                hits: list[dict[str, Any]] = []
                for pos in order:
                    row = self._rows[indices[int(pos)]]
                    hits.append(
                        {
                            "path": row["path"],
                            "heading": row["heading"],
                            "text": row["text"],
                            "score": float(scores[int(pos)]),
                        }
                    )
                return hits

            scores = self._matrix @ q
            order = np.argsort(-scores, kind="stable")[:limit]
            return [
                {
                    "path": self._rows[int(idx)]["path"],
                    "heading": self._rows[int(idx)]["heading"],
                    "text": self._rows[int(idx)]["text"],
                    "score": float(scores[int(idx)]),
                }
                for idx in order
            ]

    def count(self) -> int:
        with self._lock:
            if self._closed:
                return 0
            return len(self._rows)

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._rows = []
            self._id_to_index = {}
            self._matrix = None
