from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class IndexStatus(BaseModel):
    state: Literal["idle", "indexing", "error", "disabled"]
    indexed_chunks: int = 0
    total_files: int = 0
    last_error: str | None = None
    qmd_available: bool = False


class VaultInfo(BaseModel):
    path: str | None = None
    initialized: bool = False
    note_count: int = 0
    index: IndexStatus


class VaultOpen(BaseModel):
    path: str
    init: bool = True
