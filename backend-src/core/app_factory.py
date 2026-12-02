from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.config import Settings
from core.container import Container, NoVaultOpenError
from endpoints.v1 import git, health, notes, search, tree, vault
from services.mcp_service import build_mcp


def create_app(
    settings: Settings | None = None,
    start_services: bool = True,
    embedder_factory: Callable[[], Any] | None = None,
) -> FastAPI:
    """Create and wire the FastAPI application, routers, and MCP server."""
    cfg = settings or Settings()
    container = Container(
        settings=cfg,
        embedder_factory=embedder_factory,
        start_services=start_services,
    )
    mcp = build_mcp(container)
    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if start_services:
            container.startup(start_services=True)
        async with mcp.session_manager.run():
            try:
                yield
            finally:
                container.shutdown()

    app = FastAPI(title="Amintire API", version="0.2.0", lifespan=lifespan)
    app.state.container = container
    app.state.mcp = mcp

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(NoVaultOpenError)
    async def _handle_no_vault(_request: Request, exc: NoVaultOpenError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": str(exc) or "No vault open"},
        )

    @app.exception_handler(ValueError)
    async def _handle_value_error(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(IsADirectoryError)
    async def _handle_is_dir_error(
        _request: Request, exc: IsADirectoryError
    ) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(FileNotFoundError)
    async def _handle_not_found(
        _request: Request, exc: FileNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(FileExistsError)
    async def _handle_exists(
        _request: Request, exc: FileExistsError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    api_prefix = "/api/v1"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(vault.router, prefix=api_prefix)
    app.include_router(tree.router, prefix=api_prefix)
    app.include_router(notes.router, prefix=api_prefix)
    app.include_router(search.router, prefix=api_prefix)
    app.include_router(git.router, prefix=api_prefix)

    app.mount("/mcp", mcp_app)
    return app
