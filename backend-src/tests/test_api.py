from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from core.app_factory import create_app


def test_api_lifecycle_and_crud(tmp_vault: Path) -> None:
    app = create_app(start_services=False)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["status"] == "ok"
        assert hdata["version"] == "0.1.0"
        assert hdata["mcp_url"].endswith("/mcp/")

        # No vault open yet -> 409
        no_vault = client.get("/api/v1/notes")
        assert no_vault.status_code == 409
        assert no_vault.json()["detail"] == "No vault open"

        # Open and initialize vault
        opened = client.post(
            "/api/v1/vault/open",
            json={"path": str(tmp_vault), "init": True},
        )
        assert opened.status_code == 200
        vinfo = opened.json()
        assert vinfo["initialized"] is True
        assert vinfo["note_count"] == 1  # Seeded Welcome.md

        recent = client.get("/api/v1/vault/recent")
        assert recent.status_code == 200
        assert str(tmp_vault.resolve()) in recent.json()

        # Create note (auto-appends .md)
        created = client.post(
            "/api/v1/notes",
            json={"path": "agent1/tasks", "content": "# Tasks\n- Build backend"},
        )
        assert created.status_code == 200
        assert created.json()["path"] == "agent1/tasks.md"

        # Duplicate create -> 409
        dup = client.post(
            "/api/v1/notes",
            json={"path": "agent1/tasks.md", "content": "dup"},
        )
        assert dup.status_code == 409

        # Read note
        read = client.get("/api/v1/notes/content", params={"path": "agent1/tasks.md"})
        assert read.status_code == 200
        assert read.json()["content"] == "# Tasks\n- Build backend"

        # Update note
        upd = client.put(
            "/api/v1/notes/content",
            params={"path": "agent1/tasks.md"},
            json={"content": "# Tasks\n- Done"},
        )
        assert upd.status_code == 200
        assert (
            client.get(
                "/api/v1/notes/content", params={"path": "agent1/tasks.md"}
            ).json()["content"]
            == "# Tasks\n- Done"
        )

        # Path escape -> 400
        escape = client.get("/api/v1/notes/content", params={"path": "../secret.md"})
        assert escape.status_code == 400

        # Missing note -> 404
        missing = client.get("/api/v1/notes/content", params={"path": "nope.md"})
        assert missing.status_code == 404

        # Tree and folders
        mk = client.post("/api/v1/folders", json={"path": "empty-space"})
        assert mk.status_code == 200
        tree = client.get("/api/v1/tree")
        assert tree.status_code == 200
        child_names = [c["name"] for c in tree.json()["children"]]
        assert "agent1" in child_names
        assert "empty-space" in child_names
        assert "Welcome.md" in child_names

        rm_folder = client.delete("/api/v1/folders", params={"path": "empty-space"})
        assert rm_folder.status_code == 200

        # Move & delete note
        moved = client.post(
            "/api/v1/notes/move",
            params={"path": "agent1/tasks.md"},
            json={"new_path": "agent1/completed"},
        )
        assert moved.status_code == 200
        assert moved.json()["path"] == "agent1/completed.md"

        deleted = client.delete("/api/v1/notes", params={"path": "agent1/completed.md"})
        assert deleted.status_code == 200
        assert (
            client.get(
                "/api/v1/notes/content", params={"path": "agent1/completed.md"}
            ).status_code
            == 404
        )

        # Git status
        git_st = client.get("/api/v1/git/status")
        assert git_st.status_code == 200
        assert git_st.json()["is_repo"] is True
        assert git_st.json()["branch"] == "main"


def test_api_folder_move(tmp_vault: Path) -> None:
    app = create_app(start_services=False)
    with TestClient(app) as client:
        client.post("/api/v1/vault/open", json={"path": str(tmp_vault), "init": True})
        client.post("/api/v1/notes", json={"path": "old-agent/memo.md", "content": "hi"})

        moved = client.post("/api/v1/folders/move?path=old-agent", json={"new_path": "new-agent"})
        assert moved.status_code == 200
        assert moved.json() == {"path": "new-agent"}
        assert client.get("/api/v1/notes/content?path=new-agent/memo.md").json()["content"] == "hi"

        assert client.post("/api/v1/folders/move?path=missing", json={"new_path": "x"}).status_code == 404
        assert client.post("/api/v1/folders/move?path=new-agent", json={"new_path": "../escape"}).status_code == 400
