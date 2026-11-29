from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)
from watchfiles import Change, watch

from core.config import Settings
from core.logging import get_logger
from data.models.vault import IndexStatus
from data.repository.fs_repository import FsRepository
from data.repository.qmd_repository import QmdRepository
from data.repository.vector_repository import VectorRepository

logger = get_logger(__name__)

_HEADER_SPLITS = [("#", "h1"), ("##", "h2"), ("###", "h3")]


def chunk_markdown(
    path: str,
    content: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[dict[str, Any]]:
    """Split a Markdown document by headings and character length."""
    if not content.strip():
        return []

    file_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=_HEADER_SPLITS,
        strip_headers=False,
    )
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    header_docs = header_splitter.split_text(content)
    split_docs = text_splitter.split_documents(header_docs)

    chunks: list[dict[str, Any]] = []
    for doc in split_docs:
        text = doc.page_content.strip()
        if not text:
            continue
        heading = " > ".join(
            str(doc.metadata[key]).strip()
            for key in ("h1", "h2", "h3")
            if doc.metadata.get(key)
        )
        idx = len(chunks)
        chunk_id = hashlib.sha1(f"{path}:{idx}:{text}".encode("utf-8")).hexdigest()[:32]
        chunks.append(
            {
                "id": chunk_id,
                "path": path,
                "heading": heading,
                "text": text,
                "file_hash": file_hash,
            }
        )
    return chunks


class IndexingService:
    """Synchronizes Markdown vault files into Milvus Lite and qmd indexes."""

    def __init__(
        self,
        vault: Path,
        vector_repo: VectorRepository,
        qmd_repo: QmdRepository,
        settings: Settings,
        embedder_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._vault = vault.resolve()
        self._fs_repo = FsRepository(self._vault)
        self._vector_repo = vector_repo
        self._qmd_repo = qmd_repo
        self._settings = settings
        self._embedder_factory = embedder_factory

        self._embedder: Any | None = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self._state: Literal["idle", "indexing", "error", "disabled"] = "idle"
        self._last_error: str | None = None
        self._total_files: int = len(self._fs_repo.list_notes())
        self._indexed_chunks: int = self._vector_repo.count()

    def _get_embedder(self) -> Any:
        if self._embedder is None:
            if self._embedder_factory is not None:
                self._embedder = self._embedder_factory()
            else:
                from fastembed import TextEmbedding

                self._embedder = TextEmbedding(
                    model_name=self._settings.embed_model,
                    # fastembed defaults to the system temp dir, which macOS
                    # purges: keep the model with the app's data instead.
                    cache_dir=str(self._settings.models_dir),
                )
        return self._embedder

    def embedder_available(self) -> bool:
        try:
            self._get_embedder()
            return True
        except Exception as exc:
            logger.warning("Embedder unavailable: %s", exc)
            return False

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        embedder = self._get_embedder()
        raw = list(embedder.embed(texts))
        return [[float(x) for x in vec] for vec in raw]

    def embed_query(self, query: str) -> list[float]:
        embedder = self._get_embedder()
        raw = list(embedder.query_embed([query]))
        if not raw:
            raise RuntimeError("Embedder returned no query embedding")
        return [float(x) for x in raw[0]]

    def chunk(self, path: str, content: str) -> list[dict[str, Any]]:
        return chunk_markdown(
            path=path,
            content=content,
            chunk_size=self._settings.chunk_size,
            chunk_overlap=self._settings.chunk_overlap,
        )

    def status(self) -> IndexStatus:
        return IndexStatus(
            state=self._state,
            indexed_chunks=self._indexed_chunks,
            total_files=self._total_files,
            last_error=self._last_error,
            qmd_available=self._qmd_repo.available(),
        )

    def _index_content_locked(self, path: str, content: str) -> None:
        self._vector_repo.delete_by_path(path)
        chunks = self.chunk(path, content)
        if not chunks:
            return
        vectors = self.embed_passages([c["text"] for c in chunks])
        for chunk, vector in zip(chunks, vectors, strict=True):
            chunk["vector"] = vector
        self._vector_repo.upsert_chunks(chunks)

    def _refresh_counts_locked(self) -> None:
        self._total_files = len(self._fs_repo.list_notes())
        self._indexed_chunks = self._vector_repo.count()

    def reindex_all(self) -> IndexStatus:
        with self._lock:
            self._state = "indexing"
            self._last_error = None
            try:
                notes = self._fs_repo.list_notes()
                self._total_files = len(notes)
                existing_hashes = self._vector_repo.file_hashes()
                current_paths = {n.path for n in notes}

                for removed_path in set(existing_hashes) - current_paths:
                    self._vector_repo.delete_by_path(removed_path)

                for meta in notes:
                    if self._stop_event.is_set():
                        break
                    try:
                        note = self._fs_repo.read(meta.path)
                    except FileNotFoundError:
                        continue
                    file_hash = hashlib.sha256(note.content.encode("utf-8")).hexdigest()
                    if existing_hashes.get(note.path) == file_hash:
                        continue
                    self._index_content_locked(note.path, note.content)

                self._indexed_chunks = self._vector_repo.count()

                if self._qmd_repo.available():
                    self._qmd_repo.ensure_collection()
                    self._qmd_repo.update()

                self._state = "idle"
            except Exception as exc:
                logger.exception("Full reindex failed: %s", exc)
                self._state = "error"
                self._last_error = str(exc)
        return self.status()

    def _reindex_file_locked(self, rel_path: str) -> None:
        try:
            note = self._fs_repo.read(rel_path)
        except (FileNotFoundError, ValueError):
            self._vector_repo.delete_by_path(rel_path)
        else:
            self._index_content_locked(note.path, note.content)
        self._refresh_counts_locked()

    def reindex_file(self, path: str) -> None:
        with self._lock:
            try:
                self._reindex_file_locked(path)
                if self._qmd_repo.available():
                    self._qmd_repo.ensure_collection()
                    self._qmd_repo.update()
            except Exception as exc:
                logger.warning("Failed to reindex %s: %s", path, exc)
                self._last_error = str(exc)

    def remove_file(self, path: str) -> None:
        with self._lock:
            try:
                self._vector_repo.delete_by_path(path)
                self._refresh_counts_locked()
                if self._qmd_repo.available():
                    self._qmd_repo.update()
            except Exception as exc:
                logger.warning("Failed to remove %s from index: %s", path, exc)
                self._last_error = str(exc)

    def _watch_filter(self, _change: Change, path_str: str) -> bool:
        try:
            rel = Path(path_str).resolve().relative_to(self._vault)
        except ValueError:
            return False
        if any(part.startswith(".") for part in rel.parts):
            return False
        return rel.suffix.lower() == ".md"

    def _background_loop(self) -> None:
        self.reindex_all()
        if self._stop_event.is_set():
            return

        try:
            for changes in watch(
                self._vault,
                stop_event=self._stop_event,
                watch_filter=self._watch_filter,
            ):
                if self._stop_event.is_set():
                    break
                changed_any = False
                with self._lock:
                    for change, raw_path in changes:
                        try:
                            rel = (
                                Path(raw_path)
                                .resolve()
                                .relative_to(self._vault)
                                .as_posix()
                            )
                        except ValueError:
                            continue
                        changed_any = True
                        try:
                            if change == Change.deleted:
                                self._vector_repo.delete_by_path(rel)
                                self._refresh_counts_locked()
                            else:
                                self._reindex_file_locked(rel)
                        except Exception as exc:
                            logger.warning("Watcher failed processing %s: %s", rel, exc)
                            self._last_error = str(exc)

                    if changed_any and self._qmd_repo.available():
                        self._qmd_repo.update()
        except Exception as exc:
            if not self._stop_event.is_set():
                logger.warning("Vault watcher stopped unexpectedly: %s", exc)

    def start_background(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._background_loop,
            name="amintire-indexer",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        self._thread = None
