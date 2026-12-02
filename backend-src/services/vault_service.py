from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from core.config import RECENT_VAULTS_MAX, Settings, load_app_state, save_app_state
from core.paths import config_path, meta_dir
from data.repository.fs_repository import FsRepository
from services.git_service import GitService

_GITIGNORE_LINES = (
    ".amintire/*.db",
    ".amintire/*.db-*",
    ".amintire/vectors.npz",
    ".amintire/vectors.json",
    ".amintire/cache/",
)

_WELCOME_CONTENT = """# Welcome to Amintire

Amintire is your local Markdown memory vault for AI agents.

## Organizing Memories

- Each **top-level folder** acts as a dedicated memory space for an agent or project (for example, `research-agent/findings.md` or `ops-agent/deploy.md`).
- All notes are plain `.md` files stored directly on disk and indexed locally for hybrid keyword + semantic search.
- Connect AI agents via the built-in MCP endpoint to read, search, and update memories automatically.
"""


class VaultService:
    """Manages vault discovery, initialization, and persistent app state."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def current(self) -> Path | None:
        state = load_app_state(self.settings)
        if not state.vault_path:
            return None
        path = Path(state.vault_path)
        return path if path.is_dir() else None

    def recent(self) -> list[str]:
        return list(load_app_state(self.settings).recent_vaults)

    @staticmethod
    def is_initialized(vault: Path) -> bool:
        return meta_dir(vault).is_dir() and config_path(vault).is_file()

    @staticmethod
    def _ensure_gitignore(vault: Path) -> None:
        gitignore = vault / ".gitignore"
        existing = gitignore.read_text(encoding="utf-8") if gitignore.is_file() else ""
        existing_lines = {line.strip() for line in existing.splitlines()}
        missing = [line for line in _GITIGNORE_LINES if line not in existing_lines]
        if not missing:
            return
        prefix = ""
        if existing and not existing.endswith("\n"):
            prefix = "\n"
        updated = existing + prefix + "\n".join(missing) + "\n"
        gitignore.write_text(updated, encoding="utf-8")

    def open(self, path: str | Path, init: bool = True) -> tuple[Path, bool]:
        vault = Path(path).expanduser().resolve()
        if not vault.exists():
            raise FileNotFoundError(f"Vault directory does not exist: {path}")
        if not vault.is_dir():
            raise ValueError(f"Vault path is not a directory: {path}")

        if init:
            meta_dir(vault).mkdir(parents=True, exist_ok=True)
            cfg = config_path(vault)
            if not cfg.is_file():
                cfg.write_text(
                    json.dumps(
                        {
                            "version": 1,
                            "created": datetime.now(timezone.utc).isoformat(),
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            self._ensure_gitignore(vault)
            GitService(vault).init()

            fs_repo = FsRepository(vault)
            if not fs_repo.list_notes():
                fs_repo.write("Welcome.md", _WELCOME_CONTENT)
            initialized = True
        else:
            initialized = self.is_initialized(vault)

        state = load_app_state(self.settings)
        vault_str = str(vault)
        recent = [vault_str, *(p for p in state.recent_vaults if p != vault_str)]
        state.vault_path = vault_str
        state.recent_vaults = recent[:RECENT_VAULTS_MAX]
        save_app_state(self.settings, state)

        return vault, initialized
