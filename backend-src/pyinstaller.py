from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
MAIN_SCRIPT = BACKEND_DIR / "main.py"
BINARIES_DIR = REPO_ROOT / "frontend" / "binaries"
BINARY_NAME = "api"

_MILVUS_PACKAGES = (
    "milvus_lite",
    "pymilvus",
)

COLLECT_ALL_PACKAGES = (
    *(() if sys.platform == "win32" else _MILVUS_PACKAGES),
    "fastembed",
    "onnxruntime",
    "tokenizers",
    "langchain_text_splitters",
    "uvicorn",
)

# `mcp` is deliberately NOT collect-all'd: that would import `mcp.cli`, which
# needs the optional `typer` extra. Normal import analysis covers the server
# modules we use; these hidden imports cover its lazily-imported transports.
EXTRA_HIDDEN_IMPORTS = (
    "mcp.server.mcpserver",
    "mcp.server.streamable_http",
    "mcp.server.streamable_http_manager",
    "send2trash",
)

LOCAL_PACKAGES = (
    "core",
    "data",
    "services",
    "endpoints",
)


def _rustc_host_triple() -> str:
    try:
        rustc = shutil.which("rustc") or "rustc"
        rustc_output = subprocess.check_output(
            [rustc, "-Vv"],
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        host_info = next(
            (
                line.split(": ", 1)[1].strip()
                for line in rustc_output.splitlines()
                if line.startswith("host:")
            ),
            "",
        )
        if host_info:
            logger.info("Rust host triple: %s", host_info)
            return host_info
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        logger.warning("Failed to get rustc host information: %s", exc)
    return "unknown-host"


def build() -> None:
    logger.info("Building Amintire FastAPI sidecar binary...")
    args: list[str] = [
        str(MAIN_SCRIPT),
        "--onefile",
        f"--name={BINARY_NAME}",
        f"--paths={BACKEND_DIR}",
        "--noconfirm",
    ]
    for pkg in COLLECT_ALL_PACKAGES:
        args.append(f"--collect-all={pkg}")
    for mod in EXTRA_HIDDEN_IMPORTS:
        args.append(f"--hidden-import={mod}")
    for pkg in LOCAL_PACKAGES:
        args.append(f"--hidden-import={pkg}")
        args.append(f"--collect-submodules={pkg}")

    PyInstaller.__main__.run(args)
    post_build()


def post_build() -> None:
    logger.info("Running post-build steps...")
    BINARIES_DIR.mkdir(parents=True, exist_ok=True)
    host_triple = _rustc_host_triple()

    dist_dir = Path("dist")
    file_suffix = ".exe" if (dist_dir / f"{BINARY_NAME}.exe").exists() else ""
    source_file = dist_dir / f"{BINARY_NAME}{file_suffix}"
    destination_file = BINARIES_DIR / f"{BINARY_NAME}-{host_triple}{file_suffix}"

    if source_file.exists():
        if destination_file.exists():
            destination_file.unlink()
        shutil.move(str(source_file), str(destination_file))
        logger.info("Moved binary to %s", destination_file)
    else:
        logger.error("Expected built binary not found: %s", source_file)

    logger.info("Cleaning up temporary build artifacts...")
    for cleanup_dir in (Path("dist"), Path("build")):
        if cleanup_dir.exists():
            shutil.rmtree(cleanup_dir)
            logger.info("Removed %s", cleanup_dir)

    spec_file = Path(f"{BINARY_NAME}.spec")
    if spec_file.exists():
        spec_file.unlink()
        logger.info("Removed %s", spec_file)


if __name__ == "__main__":
    build()
