from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

RECENT_VAULTS_MAX = 8


def _default_state_dir() -> Path:
    override = os.environ.get("AMINTIRE_STATE_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Amintire"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "Amintire"
        return Path.home() / "AppData" / "Roaming" / "Amintire"
    xdg_data = os.environ.get("XDG_DATA_HOME")
    if xdg_data:
        return Path(xdg_data).expanduser() / "amintire"
    return Path.home() / ".local" / "share" / "amintire"


def _default_trash_dir() -> Path | None:
    """Deleted notes go to the Trash so they can be restored.
    AMINTIRE_TRASH_DIR overrides it (tests); an empty value means delete for good.
    On macOS defaults to ~/.Trash; on other OSes stays None (FsRepository uses send2trash)."""
    override = os.environ.get("AMINTIRE_TRASH_DIR")
    if override is not None:
        return Path(override).expanduser() if override else None
    if sys.platform == "darwin":
        trash = Path.home() / ".Trash"
        return trash if trash.is_dir() else None
    return None


class Settings(BaseModel):
    api_port: int = 47821
    embed_model: str = "BAAI/bge-small-en-v1.5"
    chunk_size: int = 800
    chunk_overlap: int = 120
    # Vector hits are kept only if cosine >= vector_min_score AND within
    # vector_relative_window of the best hit (see services/search_service.py).
    vector_min_score: float = 0.5
    vector_relative_window: float = 0.08
    qmd_index_name: str = "amintire"
    app_state_dir: Path = Field(default_factory=_default_state_dir)
    trash_dir: Path | None = Field(default_factory=_default_trash_dir)

    @property
    def models_dir(self) -> Path:
        """Where the embedding model is cached (survives temp-dir cleanup)."""
        return self.app_state_dir / "models"

    @property
    def state_file(self) -> Path:
        return self.app_state_dir / "app_state.json"


class AppState(BaseModel):
    vault_path: str | None = None
    recent_vaults: list[str] = Field(default_factory=list)


def load_app_state(settings: Settings) -> AppState:
    path = settings.state_file
    if not path.is_file():
        return AppState()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return AppState.model_validate(raw)
    except Exception:
        return AppState()


def save_app_state(settings: Settings, state: AppState) -> None:
    state_dir = settings.app_state_dir
    state_dir.mkdir(parents=True, exist_ok=True)
    trimmed = AppState(
        vault_path=state.vault_path,
        recent_vaults=state.recent_vaults[:RECENT_VAULTS_MAX],
    )
    payload = json.dumps(trimmed.model_dump(), indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=state_dir, prefix=".app_state-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, settings.state_file)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
