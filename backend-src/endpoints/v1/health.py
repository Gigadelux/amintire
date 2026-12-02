from __future__ import annotations

from fastapi import APIRouter, Depends

from core.container import Container, get_container

router = APIRouter(tags=["health"])

API_VERSION = "0.2.0"


@router.get("/health")
def get_health(container: Container = Depends(get_container)) -> dict[str, str]:
    return {
        "status": "ok",
        "version": API_VERSION,
        "mcp_url": f"http://127.0.0.1:{container.settings.api_port}/mcp/",
    }
