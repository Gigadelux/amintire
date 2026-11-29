from __future__ import annotations

import subprocess
from pathlib import Path

from services.git_service import GitService


def test_git_service_init_commit_and_push_to_bare_remote(
    tmp_path: Path, tmp_vault: Path
) -> None:
    bare_remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", str(bare_remote)],
        check=True,
        capture_output=True,
        text=True,
    )

    git = GitService(tmp_vault)
    assert git.is_repo() is False
    assert git.status().is_repo is False

    assert git.init() is True
    assert git.is_repo() is True

    (tmp_vault / "notes.md").write_text("# Hello\nWorld\n", encoding="utf-8")
    st = git.status()
    assert st.is_repo is True
    assert st.branch == "main"
    assert st.dirty is True
    assert any(c.path == "notes.md" for c in st.changes)

    st_remote = git.set_remote(str(bare_remote))
    assert st_remote.remote_url == str(bare_remote)

    result = git.commit_and_push("Initial vault commit")
    assert result.committed is True
    assert result.pushed is True
    assert result.commit_sha is not None
    assert result.error is None

    remote_head = subprocess.run(
        ["git", "--git-dir", str(bare_remote), "rev-parse", "refs/heads/main"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert remote_head == result.commit_sha

    clean_status = git.status()
    assert clean_status.dirty is False
    assert clean_status.changes == []

    noop = git.commit_and_push()
    assert noop.committed is False
    assert noop.message == "Nothing to commit"
