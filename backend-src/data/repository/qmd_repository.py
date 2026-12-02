from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from core.logging import get_logger

logger = get_logger(__name__)

_HUNK_HEADER_RE = re.compile(r"^@@\s+.*?\s+@@[^\n]*(?:\n|$)")


def collection_name_for_vault(vault: Path) -> str:
    digest = hashlib.sha1(str(vault.resolve()).encode("utf-8")).hexdigest()[:10]
    return f"amintire-{digest}"


class QmdRepository:
    """Wrapper around the local `qmd` CLI for BM25 keyword search."""

    def __init__(
        self,
        vault: Path,
        index_name: str,
        collection: str | None = None,
    ) -> None:
        self.vault = vault.resolve()
        self.index_name = index_name
        self.collection = collection or collection_name_for_vault(self.vault)

    @staticmethod
    def _executable() -> str | None:
        return shutil.which("qmd")

    def available(self) -> bool:
        return self._executable() is not None

    def _run(
        self, args: list[str], timeout: float = 30.0
    ) -> subprocess.CompletedProcess[str] | None:
        executable = self._executable()
        if executable is None:
            return None
        cmd = [executable, "--index", self.index_name, *args]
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
            logger.warning("qmd command failed (%s): %s", " ".join(cmd), exc)
            return None

    def ensure_collection(self) -> bool:
        if not self.available():
            return False
        listed = self._run(["collection", "list"], timeout=15.0)
        if listed is None or listed.returncode != 0:
            logger.warning(
                "qmd collection list failed: %s",
                listed.stderr.strip() if listed else "no result",
            )
            return False

        if self.collection in listed.stdout:
            return True

        added = self._run(
            ["collection", "add", str(self.vault), "--name", self.collection],
            timeout=30.0,
        )
        if added is None or added.returncode != 0:
            logger.warning(
                "qmd collection add failed: %s",
                added.stderr.strip() if added else "no result",
            )
            return False
        return True

    def update(self) -> bool:
        if not self.available():
            return False
        res = self._run(["update"], timeout=60.0)
        if res is None or res.returncode != 0:
            logger.warning(
                "qmd update failed: %s",
                res.stderr.strip() if res else "no result",
            )
            return False
        return True

    def _extract_path(self, file_uri: str) -> str:
        prefix = f"qmd://{self.collection}/"
        if file_uri.startswith(prefix):
            rel = file_uri[len(prefix) :]
        elif file_uri.startswith("qmd://"):
            rest = file_uri[len("qmd://") :]
            _, _, rel = rest.partition("/")
        else:
            rel = file_uri
        rel = rel.split("?", 1)[0]
        return rel.replace("\\", "/").lstrip("/")

    @staticmethod
    def _clean_snippet(snippet: str) -> str:
        return _HUNK_HEADER_RE.sub("", snippet, count=1).strip()

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        if not query.strip() or limit <= 0 or not self.available():
            return []

        res = self._run(
            [
                "search",
                query,
                "--format",
                "json",
                "-n",
                str(limit),
                "-c",
                self.collection,
            ],
            timeout=15.0,
        )
        if res is None or res.returncode != 0:
            if res is not None and res.stderr.strip():
                logger.warning("qmd search failed: %s", res.stderr.strip())
            return []

        raw = res.stdout.strip()
        if not raw:
            return []

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to parse qmd JSON output: %s", exc)
            return []

        items = parsed if isinstance(parsed, list) else parsed.get("results", [])
        if not isinstance(items, list):
            return []

        hits: list[dict[str, Any]] = []
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue
            file_uri = str(item.get("file", ""))
            rel_path = self._extract_path(file_uri)
            if not rel_path:
                continue
            title = str(item.get("title") or Path(rel_path).stem)
            snippet = self._clean_snippet(str(item.get("snippet", "")))
            hits.append(
                {
                    "path": rel_path,
                    "title": title,
                    "snippet": snippet,
                    "rank": idx,
                }
            )
        return hits
