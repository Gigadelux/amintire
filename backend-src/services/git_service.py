from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from core.logging import get_logger
from data.models.git import CommitResult, GhRepo, GitFileChange, GitStatus

logger = get_logger(__name__)

_BRACKET_RE = re.compile(r"\s*\[([^\]]+)\]$")
_AHEAD_RE = re.compile(r"ahead\s+(\d+)")
_BEHIND_RE = re.compile(r"behind\s+(\d+)")


class GitService:
    """Subprocess-backed git integration for an Amintire vault."""

    def __init__(self, vault: Path) -> None:
        self.vault = vault.resolve()

    def _run(
        self, args: list[str], timeout: float = 30.0
    ) -> subprocess.CompletedProcess[str] | None:
        git_bin = shutil.which("git") or "git"
        cmd = [git_bin, "-C", str(self.vault), *args]
        extra: dict[str, Any] = {}
        if sys.platform == "win32":
            extra["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            return subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
                **extra,
            )
        except (FileNotFoundError, subprocess.SubprocessError, OSError) as exc:
            logger.warning("git command failed (%s): %s", " ".join(cmd), exc)
            return None

    def is_repo(self) -> bool:
        if not (self.vault / ".git").exists():
            return False
        res = self._run(["rev-parse", "--git-dir"], timeout=10.0)
        return res is not None and res.returncode == 0

    def init(self) -> bool:
        if self.is_repo():
            return True
        res = self._run(["init", "-b", "main"], timeout=15.0)
        if res is not None and res.returncode == 0:
            return True
        fallback = self._run(["init"], timeout=15.0)
        if fallback is None or fallback.returncode != 0:
            return False
        self._run(["symbolic-ref", "HEAD", "refs/heads/main"], timeout=10.0)
        return True

    def remote_url(self) -> str | None:
        if not self.is_repo():
            return None
        res = self._run(["remote", "get-url", "origin"], timeout=10.0)
        if res is None or res.returncode != 0:
            return None
        url = res.stdout.strip()
        return url or None

    def set_remote(self, url: str) -> GitStatus:
        cleaned = url.strip()
        if not cleaned:
            raise ValueError("Remote URL must not be empty")
        if not self.is_repo():
            self.init()
        if self.remote_url() is not None:
            self._run(["remote", "set-url", "origin", cleaned], timeout=10.0)
        else:
            self._run(["remote", "add", "origin", cleaned], timeout=10.0)
        return self.status()

    @staticmethod
    def _parse_branch_header(header: str) -> tuple[str, int, int]:
        text = header[3:].strip()
        ahead = 0
        behind = 0

        bracket_match = _BRACKET_RE.search(text)
        if bracket_match:
            info = bracket_match.group(1)
            ahead_m = _AHEAD_RE.search(info)
            behind_m = _BEHIND_RE.search(info)
            if ahead_m:
                ahead = int(ahead_m.group(1))
            if behind_m:
                behind = int(behind_m.group(1))
            text = text[: bracket_match.start()].strip()

        for prefix in ("No commits yet on ", "Initial commit on "):
            if text.startswith(prefix):
                return text[len(prefix) :].strip(), ahead, behind

        if text.startswith("HEAD "):
            return "HEAD", ahead, behind

        branch = text.split("...", 1)[0].strip()
        return branch, ahead, behind

    def status(self) -> GitStatus:
        if not self.is_repo():
            return GitStatus(
                is_repo=False,
                branch="",
                remote_url=None,
                ahead=0,
                behind=0,
                changes=[],
                dirty=False,
            )

        res = self._run(["status", "--porcelain=v1", "-b", "--untracked-files=all"], timeout=15.0)
        if res is None or res.returncode != 0:
            return GitStatus(
                is_repo=True,
                branch="",
                remote_url=self.remote_url(),
                ahead=0,
                behind=0,
                changes=[],
                dirty=False,
            )

        branch = ""
        ahead = 0
        behind = 0
        changes: list[GitFileChange] = []

        for line in res.stdout.splitlines():
            if not line:
                continue
            if line.startswith("## "):
                branch, ahead, behind = self._parse_branch_header(line)
                continue
            if len(line) < 4:
                continue
            status_code = line[:2].strip() or line[:2]
            raw_path = line[3:].strip()
            if raw_path.startswith('"') and raw_path.endswith('"') and len(raw_path) >= 2:
                raw_path = raw_path[1:-1]
            changes.append(GitFileChange(path=raw_path, status=status_code))

        return GitStatus(
            is_repo=True,
            branch=branch,
            remote_url=self.remote_url(),
            ahead=ahead,
            behind=behind,
            changes=changes,
            dirty=bool(changes),
        )

    def _has_git_config(self, key: str) -> bool:
        res = self._run(["config", "--get", key], timeout=10.0)
        return res is not None and res.returncode == 0 and bool(res.stdout.strip())

    def commit_and_push(self, message: str | None = None) -> CommitResult:
        if not self.is_repo():
            return CommitResult(
                committed=False,
                pushed=False,
                commit_sha=None,
                message="",
                error="Vault is not a git repository",
            )

        st = self.status()
        if not st.changes:
            return CommitResult(
                committed=False,
                pushed=False,
                commit_sha=None,
                message="Nothing to commit",
                error=None,
            )

        add_res = self._run(["add", "-A"], timeout=30.0)
        if add_res is None or add_res.returncode != 0:
            err = (add_res.stderr or add_res.stdout or "git add failed").strip() if add_res else "git add failed"
            return CommitResult(
                committed=False,
                pushed=False,
                commit_sha=None,
                message="",
                error=err,
            )

        commit_msg = (
            message.strip()
            if message and message.strip()
            else f"amintire: update {len(st.changes)} file(s)"
        )

        commit_args: list[str] = []
        if not self._has_git_config("user.name"):
            commit_args.extend(["-c", "user.name=Amintire"])
        if not self._has_git_config("user.email"):
            commit_args.extend(["-c", "user.email=amintire@localhost"])
        commit_args.extend(["commit", "-m", commit_msg])

        commit_res = self._run(commit_args, timeout=30.0)
        if commit_res is None or commit_res.returncode != 0:
            err = (
                (commit_res.stderr or commit_res.stdout or "git commit failed").strip()
                if commit_res
                else "git commit failed"
            )
            return CommitResult(
                committed=False,
                pushed=False,
                commit_sha=None,
                message=commit_msg,
                error=err,
            )

        sha_res = self._run(["rev-parse", "HEAD"], timeout=10.0)
        commit_sha = (
            sha_res.stdout.strip()
            if sha_res is not None and sha_res.returncode == 0
            else None
        )

        pushed = False
        push_error: str | None = None
        if self.remote_url():
            push_res = self._run(["push", "-u", "origin", "HEAD"], timeout=60.0)
            if push_res is not None and push_res.returncode == 0:
                pushed = True
            else:
                push_error = (
                    (push_res.stderr or push_res.stdout or "git push failed").strip()
                    if push_res
                    else "git push failed"
                )

        return CommitResult(
            committed=True,
            pushed=pushed,
            commit_sha=commit_sha,
            message=commit_msg,
            error=push_error,
        )

    @staticmethod
    def list_github_repos() -> list[GhRepo]:
        gh_bin = shutil.which("gh")
        if gh_bin is None:
            return []
        extra: dict[str, Any] = {}
        if sys.platform == "win32":
            extra["creationflags"] = subprocess.CREATE_NO_WINDOW
        try:
            res = subprocess.run(
                [
                    gh_bin,
                    "repo",
                    "list",
                    "--limit",
                    "100",
                    "--json",
                    "nameWithOwner,url,sshUrl,isPrivate,description",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20.0,
                check=False,
                **extra,
            )
        except (FileNotFoundError, subprocess.SubprocessError, OSError) as exc:
            logger.warning("gh repo list failed: %s", exc)
            return []

        if res.returncode != 0 or not res.stdout.strip():
            return []

        try:
            items = json.loads(res.stdout)
        except json.JSONDecodeError:
            return []

        if not isinstance(items, list):
            return []

        repos: list[GhRepo] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                repos.append(
                    GhRepo(
                        name_with_owner=str(item["nameWithOwner"]),
                        url=str(item["url"]),
                        ssh_url=str(item["sshUrl"]),
                        is_private=bool(item.get("isPrivate", False)),
                        description=item.get("description"),
                    )
                )
            except KeyError:
                continue
        return repos
