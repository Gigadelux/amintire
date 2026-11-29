from __future__ import annotations

from pathlib import Path

import pytest

from data.repository.fs_repository import FsRepository


def test_crud_and_md_extension(tmp_vault: Path) -> None:
    repo = FsRepository(tmp_vault)

    created = repo.create("agent1/plan", "# Plan\nInitial")
    assert created.path == "agent1/plan.md"
    assert created.name == "plan.md"

    with pytest.raises(FileExistsError):
        repo.create("agent1/plan.md", "duplicate")

    note = repo.read("agent1/plan.md")
    assert note.content == "# Plan\nInitial"
    assert note.path == "agent1/plan.md"

    updated = repo.write("agent1/plan.md", "# Plan\nUpdated")
    assert updated.size == len("# Plan\nUpdated".encode("utf-8"))
    assert repo.read("agent1/plan.md").content == "# Plan\nUpdated"

    moved = repo.move("agent1/plan.md", "agent2/roadmap")
    assert moved.path == "agent2/roadmap.md"
    with pytest.raises(FileNotFoundError):
        repo.read("agent1/plan.md")
    assert repo.read("agent2/roadmap.md").content == "# Plan\nUpdated"

    repo.delete("agent2/roadmap.md")
    with pytest.raises(FileNotFoundError):
        repo.read("agent2/roadmap.md")


def test_list_notes_and_tree_filtering_and_ordering(tmp_vault: Path) -> None:
    repo = FsRepository(tmp_vault)

    # Hidden dirs and non-md files should be skipped.
    (tmp_vault / ".git").mkdir()
    (tmp_vault / ".git" / "ignored.md").write_text("nope", encoding="utf-8")
    (tmp_vault / ".amintire").mkdir()
    (tmp_vault / ".amintire" / "meta.md").write_text("nope", encoding="utf-8")
    (tmp_vault / "image.png").write_bytes(b"\x89PNG")

    repo.create("zebra.md", "z")
    repo.create("alpha.md", "a")
    repo.create("beta-agent/notes.md", "b")
    repo.mkdir("empty-agent")

    notes = repo.list_notes()
    assert [n.path for n in notes] == ["alpha.md", "beta-agent/notes.md", "zebra.md"]

    tree = repo.tree()
    assert tree.type == "dir"
    assert tree.path == ""
    # Dirs first (alphabetical), then files (alphabetical).
    assert [(c.name, c.type) for c in tree.children] == [
        ("beta-agent", "dir"),
        ("empty-agent", "dir"),
        ("alpha.md", "file"),
        ("zebra.md", "file"),
    ]
    empty_node = tree.children[1]
    assert empty_node.children == []


def test_mkdir_and_rmdir(tmp_vault: Path) -> None:
    repo = FsRepository(tmp_vault)
    created = repo.mkdir("ops/runbooks")
    assert created == "ops/runbooks"

    repo.create("ops/runbooks/deploy.md", "# Deploy")
    with pytest.raises(OSError):
        repo.rmdir("ops/runbooks")

    repo.delete("ops/runbooks/deploy.md")
    repo.rmdir("ops/runbooks")
    assert not (tmp_vault / "ops" / "runbooks").exists()


def test_fs_repository_rejects_escape(tmp_vault: Path) -> None:
    repo = FsRepository(tmp_vault)
    with pytest.raises(ValueError):
        repo.write("../escape.md", "bad")
    with pytest.raises(ValueError):
        repo.read(".git/config")


def test_move_dir_renames_folder_with_contents(tmp_path) -> None:
    import pytest

    from data.repository.fs_repository import FsRepository

    fs = FsRepository(tmp_path)
    fs.create("agent-a/notes/one.md", "# one")
    assert fs.move_dir("agent-a", "agent-b") == "agent-b"
    assert [n.path for n in fs.list_notes()] == ["agent-b/notes/one.md"]

    with pytest.raises(ValueError):
        fs.move_dir("agent-b", "agent-b/notes/inside")
    fs.mkdir("other")
    with pytest.raises(FileExistsError):
        fs.move_dir("agent-b", "other")
    with pytest.raises(FileNotFoundError):
        fs.move_dir("missing", "x")


def test_deletes_go_to_trash_and_never_collide(tmp_path) -> None:
    from data.repository.fs_repository import FsRepository

    vault, trash = tmp_path / "vault", tmp_path / "test-trash"
    vault.mkdir()
    trash.mkdir()
    fs = FsRepository(vault, trash_dir=trash)

    fs.create("agent/a.md", "first")
    fs.delete("agent/a.md")
    fs.create("agent/a.md", "second")
    fs.delete("agent/a.md")  # same name again: must not overwrite the first
    fs.create("agent/a.md", "third")
    fs.delete("agent/a.md")  # and again within the same second
    contents = sorted(p.read_text() for p in trash.iterdir())
    assert contents == ["first", "second", "third"]

    fs.create("agent/b.md", "x")
    fs.delete_dir("agent")  # non-empty folder
    assert not (vault / "agent").exists()
    assert (trash / "agent" / "b.md").read_text() == "x"


def test_delete_without_trash_is_permanent(tmp_path) -> None:
    from data.repository.fs_repository import FsRepository

    fs = FsRepository(tmp_path)
    fs.create("x/y.md", "z")
    fs.delete_dir("x")
    assert not (tmp_path / "x").exists()
