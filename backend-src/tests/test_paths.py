from __future__ import annotations

import sys
from pathlib import Path

import pytest

from core.paths import VAULT_META_DIR, config_path, db_path, meta_dir, safe_resolve


def test_meta_helpers(tmp_vault: Path) -> None:
    assert meta_dir(tmp_vault) == tmp_vault / VAULT_META_DIR
    assert db_path(tmp_vault) == tmp_vault / VAULT_META_DIR / "memory.db"
    assert config_path(tmp_vault) == tmp_vault / VAULT_META_DIR / "config.json"


def test_safe_resolve_valid_paths(tmp_vault: Path) -> None:
    resolved = safe_resolve(tmp_vault, "agent1/notes.md")
    assert resolved == (tmp_vault / "agent1" / "notes.md").resolve()

    normalized = safe_resolve(tmp_vault, "agent1/sub/../notes.md")
    assert normalized == (tmp_vault / "agent1" / "notes.md").resolve()


@pytest.mark.parametrize(
    "bad_rel",
    [
        "../outside.md",
        "agent1/../../outside.md",
        "/etc/passwd",
        ".git",
        ".git/config",
        "nested/.git/HEAD",
        ".amintire",
        ".amintire/config.json",
        "notes\x00.md",
    ],
)
def test_safe_resolve_rejects_forbidden_or_escaping(
    tmp_vault: Path, bad_rel: str
) -> None:
    with pytest.raises(ValueError):
        safe_resolve(tmp_vault, bad_rel)


def test_safe_resolve_rejects_symlink_escape(tmp_path: Path, tmp_vault: Path) -> None:
    outside = tmp_path / "secret.md"
    outside.write_text("secret", encoding="utf-8")
    link = tmp_vault / "escape.md"
    try:
        link.symlink_to(outside)
    except OSError:
        if sys.platform == "win32":
            pytest.skip("Creating symlinks on Windows requires Developer Mode or admin")
        raise

    with pytest.raises(ValueError):
        safe_resolve(tmp_vault, "escape.md")


def test_models_dir_lives_in_app_state(tmp_path, monkeypatch) -> None:
    """The embedding model must not be cached in the purgeable system temp dir."""
    import tempfile

    from core.config import Settings

    monkeypatch.setenv("AMINTIRE_STATE_DIR", str(tmp_path))
    models = Settings().models_dir
    assert models == tmp_path / "models"
    assert not str(models).startswith(tempfile.gettempdir())
