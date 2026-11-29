from __future__ import annotations

from pydantic import BaseModel, Field


class GitFileChange(BaseModel):
    path: str
    status: str


class GitStatus(BaseModel):
    is_repo: bool
    branch: str = ""
    remote_url: str | None = None
    ahead: int = 0
    behind: int = 0
    changes: list[GitFileChange] = Field(default_factory=list)
    dirty: bool = False


class CommitRequest(BaseModel):
    message: str | None = None


class CommitResult(BaseModel):
    committed: bool
    pushed: bool = False
    commit_sha: str | None = None
    message: str = ""
    error: str | None = None


class RemoteSet(BaseModel):
    url: str


class GhRepo(BaseModel):
    name_with_owner: str
    url: str
    ssh_url: str
    is_private: bool
    description: str | None = None
