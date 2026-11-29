from __future__ import annotations

from fastapi import APIRouter, Depends

from core.container import Container, get_container
from data.models.vault import IndexStatus, VaultInfo, VaultOpen

router = APIRouter(prefix="/vault", tags=["vault"])


@router.get("", response_model=VaultInfo)
def get_vault(container: Container = Depends(get_container)) -> VaultInfo:
    return container.vault_info()


@router.post("/open", response_model=VaultInfo)
def open_vault(
    payload: VaultOpen,
    container: Container = Depends(get_container),
) -> VaultInfo:
    return container.open_vault(
        path=payload.path,
        init=payload.init,
        start_background=container.start_services,
    )


@router.get("/recent", response_model=list[str])
def get_recent_vaults(container: Container = Depends(get_container)) -> list[str]:
    return container.vault_service.recent()


@router.post("/reindex", response_model=IndexStatus)
def reindex_vault(container: Container = Depends(get_container)) -> IndexStatus:
    indexing = container.require_indexing()
    return indexing.reindex_all()
