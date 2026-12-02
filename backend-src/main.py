from __future__ import annotations

import argparse
import os
import sys

# Milvus Lite talks gRPC; we also spawn git/qmd subprocesses, which makes gRPC
# log noisy (harmless) fork warnings. Must be set before grpc is imported.
os.environ.setdefault("GRPC_ENABLE_FORK_SUPPORT", "0")
os.environ.setdefault("GRPC_VERBOSITY", "ERROR")
import threading
import time

import uvicorn

from core.app_factory import create_app
from core.config import Settings
from core.logging import get_logger

logger = get_logger(__name__)


def _pid_is_alive(pid: int) -> bool:
    """Return True if a process with the given PID is still running."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        process_query_limited_information = 0x1000
        still_active = 259
        error_access_denied = 5

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.GetExitCodeProcess.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint32),
        ]
        kernel32.GetExitCodeProcess.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.restype = ctypes.c_int

        handle = kernel32.OpenProcess(process_query_limited_information, 0, pid)
        if not handle:
            return ctypes.get_last_error() == error_access_denied
        try:
            exit_code = ctypes.c_uint32(0)
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == still_active
        finally:
            kernel32.CloseHandle(handle)

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _start_pid_watcher(pid: int) -> None:
    """Exit the sidecar process immediately if the parent PID disappears."""

    def _watch() -> None:
        while True:
            time.sleep(2.0)
            if not _pid_is_alive(pid):
                logger.info("Watched PID %d exited; terminating sidecar.", pid)
                os._exit(0)

    thread = threading.Thread(target=_watch, name="amintire-pid-watcher", daemon=True)
    thread.start()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Amintire FastAPI + MCP sidecar")
    parser.add_argument("--port", type=int, default=47821, help="Port to bind")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind")
    parser.add_argument(
        "--watch-pid",
        type=int,
        default=None,
        help="Optional parent PID; exit if it terminates",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.watch_pid is not None:
        _start_pid_watcher(args.watch_pid)

    settings = Settings(api_port=args.port)
    app = create_app(settings=settings, start_services=True)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
