from __future__ import annotations

from pathlib import Path

VAULT_META_DIR = ".amintire"
_FORBIDDEN_PARTS = {".git", VAULT_META_DIR}


def meta_dir(vault: Path) -> Path:
    return vault / VAULT_META_DIR


def db_path(vault: Path) -> Path:
    return meta_dir(vault) / "memory.db"


def config_path(vault: Path) -> Path:
    return meta_dir(vault) / "config.json"


def safe_resolve(vault: Path, rel: str) -> Path:
    """Resolve `rel` inside `vault`, rejecting escapes and .git/.amintire access."""
    if "\x00" in rel:
        raise ValueError("Path contains null byte")

    normalized = rel.replace("\\", "/")
    raw = Path(normalized)
    if normalized.startswith("/") or raw.is_absolute() or bool(raw.drive):
        raise ValueError(f"Absolute paths are not allowed: {rel}")

    vault_root = vault.resolve()
    target = (vault_root / raw).resolve()

    try:
        relative = target.relative_to(vault_root)
    except ValueError as exc:
        raise ValueError(f"Path escapes vault: {rel}") from exc

    if any(part in _FORBIDDEN_PARTS for part in relative.parts):
        raise ValueError(f"Access to restricted directory is forbidden: {rel}")

    return target
