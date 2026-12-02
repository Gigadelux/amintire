from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from core.logging import get_logger
from core.paths import safe_resolve
from data.models.note import Note, NoteMeta, TreeNode

logger = get_logger(__name__)


class FsRepository:
    """Filesystem repository for Markdown notes inside a vault directory."""

    def __init__(self, vault: Path, trash_dir: Path | None = None) -> None:
        self.vault = vault.resolve()
        # None = delete permanently (the default for direct use and tests).
        self.trash_dir = trash_dir

    def _rel_posix(self, target: Path) -> str:
        return target.relative_to(self.vault).as_posix()

    def _meta(self, target: Path) -> NoteMeta:
        stat = target.stat()
        return NoteMeta(
            path=self._rel_posix(target),
            name=target.name,
            size=stat.st_size,
            modified=stat.st_mtime,
        )

    @staticmethod
    def ensure_md_extension(rel: str) -> str:
        cleaned = rel.strip().replace("\\", "/")
        if not cleaned or cleaned.endswith("/"):
            raise ValueError(f"Invalid note path: {rel}")
        if not Path(cleaned).suffix:
            cleaned = f"{cleaned}.md"
        return cleaned

    def list_notes(self) -> list[NoteMeta]:
        notes: list[NoteMeta] = []
        for dirpath, dirnames, filenames in os.walk(self.vault):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            current_dir = Path(dirpath)
            for fname in sorted(filenames):
                if fname.startswith("."):
                    continue
                if not fname.lower().endswith(".md"):
                    continue
                full = current_dir / fname
                if full.is_file():
                    notes.append(self._meta(full))
        notes.sort(key=lambda n: n.path.lower())
        return notes

    def tree(self) -> TreeNode:
        return self._build_tree(self.vault, rel_path="")

    def _build_tree(self, directory: Path, rel_path: str) -> TreeNode:
        dirs: list[TreeNode] = []
        files: list[TreeNode] = []

        try:
            entries = list(directory.iterdir())
        except OSError:
            entries = []

        for entry in entries:
            name = entry.name
            if name.startswith("."):
                continue
            child_rel = f"{rel_path}/{name}" if rel_path else name
            if entry.is_dir():
                try:
                    entry.resolve().relative_to(self.vault)
                except ValueError:
                    continue
                dirs.append(self._build_tree(entry, child_rel))
            elif entry.is_file() and entry.suffix.lower() == ".md":
                files.append(
                    TreeNode(name=name, path=child_rel, type="file", children=[])
                )

        dirs.sort(key=lambda n: (n.name.lower(), n.name))
        files.sort(key=lambda n: (n.name.lower(), n.name))
        return TreeNode(
            name=directory.name if rel_path else self.vault.name,
            path=rel_path,
            type="dir",
            children=[*dirs, *files],
        )

    def read(self, rel: str) -> Note:
        target = safe_resolve(self.vault, rel)
        if not target.is_file():
            raise FileNotFoundError(f"Note not found: {rel}")
        content = target.read_text(encoding="utf-8")
        stat = target.stat()
        return Note(
            path=self._rel_posix(target),
            content=content,
            modified=stat.st_mtime,
        )

    def write(self, rel: str, content: str) -> NoteMeta:
        target = safe_resolve(self.vault, rel)
        if target == self.vault or target.is_dir():
            raise ValueError(f"Target path is a directory: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=target.parent, prefix=".amintire-tmp-", suffix=".md"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(content)
            os.replace(tmp_name, target)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        return self._meta(target)

    def create(self, rel: str, content: str = "") -> NoteMeta:
        normalized = self.ensure_md_extension(rel)
        target = safe_resolve(self.vault, normalized)
        if target.exists():
            raise FileExistsError(f"Note already exists: {normalized}")
        return self.write(self._rel_posix(target), content)

    def _discard(self, target: Path) -> None:
        """Move to the trash when configured/available (recoverable), else delete."""
        if self.trash_dir is not None and self.trash_dir.is_dir():
            # Same naming scheme as Finder: "a.md", then "a 12.00.00.md", ...
            stem, suffix = (target.stem, target.suffix) if target.is_file() else (target.name, "")
            dest = self.trash_dir / target.name
            n = 1
            while dest.exists():
                tag = time.strftime("%H.%M.%S") + (f" {n}" if n > 1 else "")
                dest = self.trash_dir / f"{stem} {tag}{suffix}"
                n += 1
            shutil.move(str(target), str(dest))
            return

        if (
            self.trash_dir is None
            and sys.platform != "darwin"
            and "AMINTIRE_TRASH_DIR" not in os.environ
        ):
            try:
                from send2trash import send2trash

                send2trash(str(target))
                return
            except Exception as exc:
                logger.warning(
                    "send2trash failed for %s; deleting permanently: %s", target, exc
                )

        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

    def delete(self, rel: str) -> None:
        target = safe_resolve(self.vault, rel)
        if not target.exists():
            raise FileNotFoundError(f"Note not found: {rel}")
        if target.is_dir():
            raise IsADirectoryError(f"Path is a directory: {rel}")
        self._discard(target)

    def delete_dir(self, rel: str) -> None:
        """Delete a folder and everything in it (to the trash when available)."""
        target = safe_resolve(self.vault, rel)
        if target == self.vault:
            raise ValueError("Cannot delete the vault root")
        if not target.exists():
            raise FileNotFoundError(f"Folder not found: {rel}")
        if not target.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {rel}")
        self._discard(target)

    def move(self, rel: str, new_rel: str) -> NoteMeta:
        src = safe_resolve(self.vault, rel)
        if not src.is_file():
            raise FileNotFoundError(f"Note not found: {rel}")
        normalized_new = self.ensure_md_extension(new_rel)
        dst = safe_resolve(self.vault, normalized_new)
        if dst.exists() and dst != src:
            raise FileExistsError(f"Destination already exists: {normalized_new}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
        return self._meta(dst)

    def move_dir(self, rel: str, new_rel: str) -> str:
        """Rename/move a folder (and everything in it). Returns the new path."""
        src = safe_resolve(self.vault, rel)
        if src == self.vault:
            raise ValueError("Cannot move the vault root")
        if not src.is_dir():
            raise FileNotFoundError(f"Folder not found: {rel}")
        dst = safe_resolve(self.vault, new_rel)
        if dst == self.vault or dst.is_relative_to(src):
            raise ValueError("Cannot move a folder into itself")
        if dst.exists():
            raise FileExistsError(f"Destination already exists: {new_rel}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
        return self._rel_posix(dst)

    def mkdir(self, rel: str) -> str:
        target = safe_resolve(self.vault, rel)
        if target == self.vault:
            raise ValueError("Cannot create vault root directory")
        if target.is_file():
            raise FileExistsError(f"A file already exists at: {rel}")
        target.mkdir(parents=True, exist_ok=True)
        return self._rel_posix(target)

    def rmdir(self, rel: str) -> None:
        target = safe_resolve(self.vault, rel)
        if target == self.vault:
            raise ValueError("Cannot remove vault root directory")
        if not target.exists():
            raise FileNotFoundError(f"Directory not found: {rel}")
        if not target.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {rel}")
        target.rmdir()
