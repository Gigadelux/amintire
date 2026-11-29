from __future__ import annotations

from fastapi import APIRouter, Depends

from core.container import Container, get_container
from data.models.git import CommitRequest, CommitResult, GhRepo, GitStatus, RemoteSet
from services.git_service import GitService

router = APIRouter(prefix="/git", tags=["git"])


@router.get("/status", response_model=GitStatus)
def get_git_status(container: Container = Depends(get_container)) -> GitStatus:
    return container.require_git().status()


@router.post("/commit", response_model=CommitResult)
def commit_and_push(
    payload: CommitRequest | None = None,
    container: Container = Depends(get_container),
) -> CommitResult:
    message = payload.message if payload is not None else None
    return container.require_git().commit_and_push(message)


@router.post("/remote", response_model=GitStatus)
def set_git_remote(
    payload: RemoteSet,
    container: Container = Depends(get_container),
) -> GitStatus:
    return container.require_git().set_remote(payload.url)


@router.get("/github-repos", response_model=list[GhRepo])
def list_github_repos(container: Container = Depends(get_container)) -> list[GhRepo]:
    if container.git_service is not None:
        return container.git_service.list_github_repos()
    return GitService.list_github_repos()
