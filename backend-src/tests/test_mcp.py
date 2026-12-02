from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from core.config import Settings
from core.container import Container
from services.mcp_service import (
    GUIDE_TEXT,
    NO_VAULT_MESSAGE,
    TREE_MAX_ENTRIES,
    McpTools,
    build_mcp,
    render_tree,
)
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


def _container(fake_embedder_factory: Callable[[], FakeEmbedder]) -> Container:
    return Container(
        settings=Settings(),
        embedder_factory=fake_embedder_factory,
        start_services=False,
    )


def test_get_guide_without_vault(
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    guide = McpTools(_container(fake_embedder_factory)).get_guide()
    assert GUIDE_TEXT in guide
    assert NO_VAULT_MESSAGE in guide


def test_get_guide_includes_live_tree(
    tmp_vault: Path,
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    container = _container(fake_embedder_factory)
    try:
        container.open_vault(tmp_vault, init=True, start_background=False)
        tools = McpTools(container)
        tools.write_memory("ops/deploy.md", "# Deploy")
        tools.write_memory("shared/me.md", "# Me")

        guide = tools.get_guide()
        assert "search, don't browse" in guide.lower()
        assert "ops/  (1 note)" in guide
        assert "deploy.md" in guide
        assert "shared/" in guide
        assert "Vault-specific instructions" not in guide

        # A new note shows up on the next call: the tree is built live.
        tools.write_memory("ops/rollback.md", "# Rollback")
        assert "rollback.md" in tools.get_guide()
    finally:
        container.shutdown()


def test_get_guide_appends_vault_guide(
    tmp_vault: Path,
    fake_embedder_factory: Callable[[], FakeEmbedder],
) -> None:
    container = _container(fake_embedder_factory)
    try:
        container.open_vault(tmp_vault, init=True, start_background=False)
        tools = McpTools(container)
        tools.write_memory("00_AI_GUIDE.md", "Skip the characters/ folder.")
        guide = tools.get_guide()
        assert "Vault-specific instructions (from `00_AI_GUIDE.md`)" in guide
        assert "Skip the characters/ folder." in guide
    finally:
        container.shutdown()


def test_render_tree_caps_entries(tmp_path: Path) -> None:
    from data.repository.fs_repository import FsRepository

    fs = FsRepository(tmp_path)
    for i in range(TREE_MAX_ENTRIES + 20):
        fs.write(f"bulk/note-{i:04d}.md", "x")
    rendered = render_tree(fs.tree())
    assert "more entries" in rendered
    assert len(rendered.splitlines()) <= TREE_MAX_ENTRIES + 1
