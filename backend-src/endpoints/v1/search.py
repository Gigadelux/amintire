from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from core.container import Container, get_container
from data.models.search import SearchResponse

router = APIRouter(tags=["search"])


@router.get("/search", response_model=SearchResponse)
def search_notes(
    q: str = Query(default=""),
    limit: int = Query(default=10, ge=1, le=100),
    folder: str | None = Query(default=None),
    container: Container = Depends(get_container),
) -> SearchResponse:
    search_svc = container.require_search()
    return search_svc.search(query=q, limit=limit, folder=folder)
