from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from core.config import Settings
from core.container import Container
from services.mcp_service import GUIDE_TEXT, NO_VAULT_MESSAGE, McpTools, build_mcp
from tests.conftest import FakeEmbedder


def test_mcp_tools_require_open_vault(
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    container = Container(
        settings=Settings(),
        embedder_factory=fake_embedder_factory,
        start_services=False,
    )
    tools = McpTools(container)

    with pytest.raises(RuntimeError, match=NO_VAULT_MESSAGE):
        tools.list_memories()
    with pytest.raises(RuntimeError, match=NO_VAULT_MESSAGE):
        tools.read_memory("agent1/notes.md")
    with pytest.raises(RuntimeError, match=NO_VAULT_MESSAGE):
        tools.search_memory("deploy")
    with pytest.raises(RuntimeError, match=NO_VAULT_MESSAGE):
        tools.write_memory("agent1/notes.md", "hi")
    with pytest.raises(RuntimeError, match=NO_VAULT_MESSAGE):
        tools.append_memory("agent1/notes.md", "hi")


def test_mcp_tools_end_to_end(
    tmp_vault: Path,
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    container = Container(
        settings=Settings(),
        embedder_factory=fake_embedder_factory,
        start_services=False,
    )
    try:
        container.open_vault(tmp_vault, init=True, start_background=False)
        tools = McpTools(container)
        mcp = build_mcp(container)

        # Verify MCP server registers expected tools and guide resource.
        assert mcp.name == "amintire"
        assert "top-level folders" in GUIDE_TEXT.lower()

        saved_path = tools.write_memory(
            "ops/deploy",
            "# Deploy\nRun helm upgrade on the production cluster.",
        )
        assert saved_path == "ops/deploy.md"
        assert "helm upgrade" in tools.read_memory("ops/deploy.md")

        appended_path = tools.append_memory(
            "ops/deploy.md",
            "## Rollback\nUse helm rollback if readiness checks fail.",
        )
        assert appended_path == "ops/deploy.md"
        full = tools.read_memory("ops/deploy.md")
        assert "production cluster.\n\n## Rollback" in full

        created_via_append = tools.append_memory(
            "research/findings",
            "# Findings\nHybrid search improves recall.",
        )
        assert created_via_append == "research/findings.md"

        all_memories = tools.list_memories()
        all_paths = [m["path"] for m in all_memories]
        assert "ops/deploy.md" in all_paths
        assert "research/findings.md" in all_paths

        ops_only = tools.list_memories(folder="ops")
        assert [m["path"] for m in ops_only] == ["ops/deploy.md"]

        hits = tools.search_memory("helm upgrade production cluster", folder="ops")
        assert hits
        assert hits[0]["path"] == "ops/deploy.md"
        assert set(hits[0].keys()) == {"path", "title", "snippet", "score"}
    finally:
        container.shutdown()
