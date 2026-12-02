"""
Aurora 2024 Desktop Launcher.
Starts the local FastAPI backend and launches a dedicated Windows WebView2 desktop window.
Safe under both python.exe and windowless pythonw.exe / pyw.exe.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
os.chdir(ROOT_DIR)
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# When launched via pythonw.exe / pyw.exe or frozen GUI .exe, sys.stdout and sys.stderr are None,
# which crashes uvicorn's default formatter and print() calls. Redirect to a log file.
if sys.stdout is None or sys.stderr is None:
    log_dir = ROOT_DIR / "data"
    log_dir.mkdir(parents=True, exist_ok=True)
    _log_stream = open(log_dir / "aurora2024.log", "w", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_stream
    if sys.stderr is None:
        sys.stderr = _log_stream

import argparse
import socket
import threading
import time
import urllib.request
import webbrowser

import uvicorn

# Explicit imports so PyInstaller bundles all dynamic backend/script modules
import backend.pdf_exporter  # noqa: F401
import backend.roll20_exporter  # noqa: F401
import scripts.sync_5etools  # noqa: F401
from backend.server import app


def find_free_port(preferred: int = 8765) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_server(url: str, timeout: float = 15.0) -> bool:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with opener.open(f"{url}/api/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def run_server(port: int) -> None:
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
    )
    server = uvicorn.Server(config)
    server.run()


def main() -> None:
    parser = argparse.ArgumentParser(description="Aurora 2024 — D&D 5.5e Character Builder")
    parser.add_argument("--server-only", action="store_true", help="Run HTTP server without opening desktop window")
    parser.add_argument("--browser", action="store_true", help="Open in default web browser instead of desktop window")
    parser.add_argument("--port", type=int, default=0, help="Explicit port (default: auto 8765+)")
    parser.add_argument("--auto-close-sec", type=float, default=0.0, help=argparse.SUPPRESS)
    args = parser.parse_args()

    port = args.port or find_free_port(8765)
    base_url = f"http://127.0.0.1:{port}"

    if args.server_only:
        print(f"Aurora 2024 server running at {base_url}")
        run_server(port)
        return

    server_thread = threading.Thread(target=run_server, args=(port,), daemon=True)
    server_thread.start()

    if not wait_for_server(base_url):
        print(f"ERROR: Local server failed to start on {base_url}")
        return

    if args.browser:
        print(f"Opening Aurora 2024 in browser at {base_url}")
        webbrowser.open(base_url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            return

    try:
        import webview

        win = webview.create_window(
            title="Aurora 2024 — D&D 5.5e Character Builder",
            url=base_url,
            width=1500,
            height=930,
            min_size=(1120, 720),
            background_color="#0b0d14",
            text_select=True,
            hidden=bool(args.auto_close_sec > 0),
        )
        if args.auto_close_sec > 0:
            threading.Timer(args.auto_close_sec, lambda: win.destroy()).start()
        webview.start()
    except Exception as exc:
        print(f"WebView fallback to browser ({exc}): {base_url}")
        if args.auto_close_sec <= 0:
            webbrowser.open(base_url)
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
