from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from core.container import Container
from data.repository.fs_repository import FsRepository

NO_VAULT_MESSAGE = "No vault is open in Amintire"

GUIDE_TEXT = """# Amintire Memory Vault Guide

Amintire is a local Markdown memory vault for AI agents.

## Memory Spaces
- Top-level folders represent per-agent (or per-project) memory spaces, such as `researcher/notes.md` or `ops/deployments.md`.
- Keep your memories organized inside your agent's top-level folder so multiple agents can share one vault cleanly.

## Available Tools
- `list_memories(folder="")`: List Markdown memory files, optionally filtered to a single top-level folder.
- `read_memory(path)`: Read the full Markdown content of a memory note.
- `search_memory(query, folder="", limit=8)`: Run hybrid keyword + semantic search across the vault or a specific folder.
- `write_memory(path, content)`: Create or overwrite a memory note and immediately update the search index.
- `append_memory(path, content)`: Append a new section to an existing memory note (separated by a blank line), creating it if missing.
"""


class McpTools:
    """Bound tool implementations exposed through the Amintire MCP server."""

    def __init__(self, container: Container) -> None:
        self._container = container

    def _require_fs(self) -> FsRepository:
        if self._container.fs_repo is None or self._container.vault_path is None:
            raise RuntimeError(NO_VAULT_MESSAGE)
        return self._container.fs_repo

    def list_memories(self, folder: str = "") -> list[dict[str, Any]]:
        """List Markdown memory files in the Amintire vault.

        Top-level folders in the vault serve as per-agent memory spaces (for example,
        `research-agent/` or `ops-agent/`). Pass `folder` to list only memories inside
        a specific agent's folder, or leave empty to list all memories in the vault.
        """
        fs = self._require_fs()
        notes = fs.list_notes()
        cleaned = folder.strip().strip("/")
        if cleaned:
            prefix = f"{cleaned}/"
            notes = [n for n in notes if n.path.startswith(prefix)]
        return [
            {"path": n.path, "size": n.size, "modified": n.modified}
            for n in notes
        ]

    def read_memory(self, path: str) -> str:
        """Read the full Markdown content of a memory file by vault-relative path.

        Top-level folders correspond to per-agent memory spaces (e.g., `agent-a/plan.md`).
        """
        fs = self._require_fs()
        return fs.read(path).content

    def search_memory(
        self, query: str, folder: str = "", limit: int = 8
    ) -> list[dict[str, Any]]:
        """Search memories using hybrid semantic + BM25 search.

        Top-level folders are per-agent memory spaces; pass `folder` to restrict results
        to a single agent's space or leave it empty to search the entire vault.
        """
        self._require_fs()
        search_svc = self._container.search_service
        if search_svc is None:
            raise RuntimeError("Vault search index is not initialized in Amintire")
        response = search_svc.search(query=query, limit=limit, folder=folder or None)
        return [
            {
                "path": hit.path,
                "title": hit.title,
                "snippet": hit.snippet,
                "score": hit.score,
            }
            for hit in response.hits
        ]

    def write_memory(self, path: str, content: str) -> str:
        """Create or overwrite a Markdown memory file and reindex it.

        Store notes under your agent's top-level folder (e.g., `my-agent/context.md`).
        Automatically appends `.md` if no file extension is provided. Returns the saved path.
        """
        fs = self._require_fs()
        normalized = fs.ensure_md_extension(path)
        meta = fs.write(normalized, content)
        if self._container.indexing_service is not None:
            self._container.indexing_service.reindex_file(meta.path)
        return meta.path

    def append_memory(self, path: str, content: str) -> str:
        """Append content to a Markdown memory file separated by a blank line.

        Creates the file if it does not exist yet (auto-appending `.md` when missing)
        and reindexes it immediately. Top-level folders act as per-agent memory spaces.
        """
        fs = self._require_fs()
        normalized = fs.ensure_md_extension(path)
        try:
            existing = fs.read(normalized).content
        except FileNotFoundError:
            existing = ""

        if existing.strip():
            combined = f"{existing.rstrip()}\n\n{content}"
        else:
            combined = content

        meta = fs.write(normalized, combined)
        if self._container.indexing_service is not None:
            self._container.indexing_service.reindex_file(meta.path)
        return meta.path


def build_mcp(container: Container) -> MCPServer:
    """Build the MCP server wired to the given Container.

    Transport options (stateless Streamable HTTP served at the mount root) are
    passed to ``streamable_http_app`` in ``core.app_factory``.
    """
    mcp = MCPServer(
        "amintire",
        title="Amintire",
        version="0.1.0",
        instructions=GUIDE_TEXT,
    )
    tools = McpTools(container)

    @mcp.tool()
    def list_memories(folder: str = "") -> list[dict[str, Any]]:
        """List Markdown memory files in the Amintire vault.

        Top-level folders in the vault serve as per-agent memory spaces (for example,
        `research-agent/` or `ops-agent/`). Pass `folder` to list only memories inside
        a specific agent's folder, or leave empty to list all memories in the vault.
        """
        return tools.list_memories(folder=folder)

    @mcp.tool()
    def read_memory(path: str) -> str:
        """Read the full Markdown content of a memory file by vault-relative path.

        Top-level folders correspond to per-agent memory spaces (e.g., `agent-a/plan.md`).
        """
        return tools.read_memory(path=path)

    @mcp.tool()
    def search_memory(
        query: str, folder: str = "", limit: int = 8
    ) -> list[dict[str, Any]]:
        """Search memories using hybrid semantic + BM25 search.

        Top-level folders are per-agent memory spaces; pass `folder` to restrict results
        to a single agent's space or leave it empty to search the entire vault.
        """
        return tools.search_memory(query=query, folder=folder, limit=limit)

    @mcp.tool()
    def write_memory(path: str, content: str) -> str:
        """Create or overwrite a Markdown memory file and reindex it.

        Store notes under your agent's top-level folder (e.g., `my-agent/context.md`).
        Automatically appends `.md` if no file extension is provided. Returns the saved path.
        """
        return tools.write_memory(path=path, content=content)

    @mcp.tool()
    def append_memory(path: str, content: str) -> str:
        """Append content to a Markdown memory file separated by a blank line.

        Creates the file if it does not exist yet (auto-appending `.md` when missing)
        and reindexes it immediately. Top-level folders act as per-agent memory spaces.
        """
        return tools.append_memory(path=path, content=content)

    @mcp.resource("amintire://guide")
    def amintire_guide() -> str:
        """Usage guide for AI agents working with the Amintire memory vault."""
        return GUIDE_TEXT

    return mcp
