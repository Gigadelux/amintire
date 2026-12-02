from __future__ import annotations

import shutil
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import Request

from core.config import Settings
from core.paths import db_path
from data.models.vault import IndexStatus, VaultInfo
from data.repository.fs_repository import FsRepository
from data.repository.qmd_repository import QmdRepository, collection_name_for_vault
from data.repository.vector_repository import VectorStore, create_vector_repository
from services.git_service import GitService
from services.indexing_service import IndexingService
from services.search_service import SearchService
from services.vault_service import VaultService


class NoVaultOpenError(Exception):
    """Raised when an operation requires an open vault and none is active."""


class Container:
    """Dependency container holding active repositories and services."""

    def __init__(
        self,
        settings: Settings | None = None,
        embedder_factory: Callable[[], Any] | None = None,
        start_services: bool = True,
    ) -> None:
        self.settings = settings or Settings()
        self.embedder_factory = embedder_factory
        self.start_services = start_services
        self.vault_service = VaultService(self.settings)

        self._lock = threading.RLock()
        self.vault_path: Path | None = None
        self.initialized: bool = False
        self.fs_repo: FsRepository | None = None
        self.vector_repo: VectorStore | None = None
        self.qmd_repo: QmdRepository | None = None
        self.git_service: GitService | None = None
        self.indexing_service: IndexingService | None = None
        self.search_service: SearchService | None = None

    def _close_active_locked(self) -> None:
        if self.indexing_service is not None:
            self.indexing_service.stop()
        if self.vector_repo is not None:
            self.vector_repo.close()

        self.vault_path = None
        self.initialized = False
        self.fs_repo = None
        self.vector_repo = None
        self.qmd_repo = None
        self.git_service = None
        self.indexing_service = None
        self.search_service = None

    def open_vault(
        self,
        path: str | Path,
        init: bool = True,
        start_background: bool | None = None,
    ) -> VaultInfo:
        should_start = (
            self.start_services if start_background is None else start_background
        )
        with self._lock:
            vault_path, initialized = self.vault_service.open(path, init=init)
            self._close_active_locked()

            self.vault_path = vault_path
            self.initialized = initialized
            self.fs_repo = FsRepository(vault_path, trash_dir=self.settings.trash_dir)
            self.git_service = GitService(vault_path)

            if initialized:
                self.vector_repo = create_vector_repository(db_path(vault_path))
                self.qmd_repo = QmdRepository(
                    vault=vault_path,
                    index_name=self.settings.qmd_index_name,
                    collection=collection_name_for_vault(vault_path),
                )
                self.indexing_service = IndexingService(
                    vault=vault_path,
                    vector_repo=self.vector_repo,
                    qmd_repo=self.qmd_repo,
                    settings=self.settings,
                    embedder_factory=self.embedder_factory,
                )
                self.search_service = SearchService(
                    indexing=self.indexing_service,
                    vector_repo=self.vector_repo,
                    qmd_repo=self.qmd_repo,
                    min_score=self.settings.vector_min_score,
                    relative_window=self.settings.vector_relative_window,
                )
                if should_start:
                    self.indexing_service.start_background()

            return self.vault_info()

    def startup(self, start_services: bool | None = None) -> None:
        should_start = (
            self.start_services if start_services is None else start_services
        )
        current = self.vault_service.current()
        if current is not None:
            self.open_vault(current, init=False, start_background=should_start)

    def shutdown(self) -> None:
        with self._lock:
            self._close_active_locked()

    def vault_info(self) -> VaultInfo:
        with self._lock:
            if self.vault_path is None or self.fs_repo is None:
                return VaultInfo(
                    path=None,
                    initialized=False,
                    note_count=0,
                    index=IndexStatus(
                        state="disabled",
                        indexed_chunks=0,
                        total_files=0,
                        last_error=None,
                        qmd_available=shutil.which("qmd") is not None,
                    ),
                )

            note_count = len(self.fs_repo.list_notes())
            if self.indexing_service is not None:
                index_status = self.indexing_service.status()
            else:
                index_status = IndexStatus(
                    state="disabled",
                    indexed_chunks=0,
                    total_files=note_count,
                    last_error=None,
                    qmd_available=shutil.which("qmd") is not None,
                )

            return VaultInfo(
                path=str(self.vault_path),
                initialized=self.initialized,
                note_count=note_count,
                index=index_status,
            )

    def require_fs(self) -> FsRepository:
        if self.fs_repo is None:
            raise NoVaultOpenError("No vault open")
        return self.fs_repo

    def require_git(self) -> GitService:
        if self.git_service is None:
            raise NoVaultOpenError("No vault open")
        return self.git_service

    def require_indexing(self) -> IndexingService:
        if self.vault_path is None:
            raise NoVaultOpenError("No vault open")
        if self.indexing_service is None:
            raise NoVaultOpenError("Vault is not initialized for indexing")
        return self.indexing_service

    def require_search(self) -> SearchService:
        if self.vault_path is None:
            raise NoVaultOpenError("No vault open")
        if self.search_service is None:
            raise NoVaultOpenError("Vault is not initialized for search")
        return self.search_service


def get_container(request: Request) -> Container:
    return request.app.state.container
