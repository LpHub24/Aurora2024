"""
Builds BOTH executables for Aurora 2024:
1. Lightweight native Windows GUI launcher (`Aurora 2024.exe` in project root, ~40 KB)
   for local / Git repo use when Python is installed.
2. Full standalone portable package (`dist/Aurora 2024/Aurora 2024.exe`) via PyInstaller
   that runs on any Windows 10/11 PC WITHOUT requiring Python to be installed.

Usage:
    python scripts/build_exe.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ICON_PATH = ROOT_DIR / "images" / "aurora2024.ico"
CS_STUB = ROOT_DIR / "scripts" / "launcher_stub.cs"
LIGHT_EXE = ROOT_DIR / "Aurora 2024.exe"
DIST_APP_DIR = ROOT_DIR / "dist" / "Aurora 2024"


def build_lightweight_launcher() -> None:
    csc = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    if not csc.is_file() or not CS_STUB.is_file():
        print("[Launcher] Skipping C# launcher compilation (csc.exe or stub not found).")
        return
    cmd = [
        str(csc),
        "/nologo",
        "/optimize+",
        "/target:winexe",
        "/r:System.Windows.Forms.dll",
        f'/win32icon:{ICON_PATH}',
        f'/out:{LIGHT_EXE}',
        str(CS_STUB),
    ]
    subprocess.run(cmd, check=True)
    print(f"[Launcher] Built lightweight launcher: {LIGHT_EXE} ({LIGHT_EXE.stat().st_size // 1024} KB)")


def build_standalone_pyinstaller() -> None:
    print("[PyInstaller] Building standalone portable application in dist/Aurora 2024 ...")
    pyinstaller_cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "Aurora 2024",
        "--icon",
        str(ICON_PATH),
        # Exclude unrelated heavy global packages if installed on the build machine
        "--exclude-module",
        "kivy",
        "--exclude-module",
        "kivymd",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "scipy",
        "--exclude-module",
        "matplotlib",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "selenium",
        "--exclude-module",
        "tkinter",
        # Collect webview / pythonnet / uvicorn / multipart / reportlab internals cleanly
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols",
        "--hidden-import",
        "uvicorn.protocols.http",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.protocols.websockets",
        "--hidden-import",
        "uvicorn.protocols.websockets.auto",
        "--hidden-import",
        "uvicorn.lifespan",
        "--hidden-import",
        "uvicorn.lifespan.on",
        "--hidden-import",
        "multipart",
        "--hidden-import",
        "python_multipart",
        "--hidden-import",
        "backend.pdf_exporter",
        "--hidden-import",
        "backend.roll20_exporter",
        "--hidden-import",
        "scripts.sync_5etools",
        str(ROOT_DIR / "app.py"),
    ]
    subprocess.run(pyinstaller_cmd, cwd=str(ROOT_DIR), check=True)

    # Copy external assets alongside `dist/Aurora 2024/Aurora 2024.exe` so portraits, UI,
    # compendium updates, and `characters/` saves/PDFs/Roll20 exports remain directly accessible!
    for folder_name in ("frontend", "images"):
        src = ROOT_DIR / folder_name
        dst = DIST_APP_DIR / folder_name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)

    dist_data = DIST_APP_DIR / "data"
    dist_data.mkdir(parents=True, exist_ok=True)
    for data_file in ("compendium_2024.json", "roll20_2024_defaults.json"):
        s_file = ROOT_DIR / "data" / data_file
        if s_file.is_file():
            shutil.copy2(s_file, dist_data / data_file)

    dist_hb = dist_data / "homebrew"
    dist_hb.mkdir(parents=True, exist_ok=True)
    src_hb = ROOT_DIR / "data" / "homebrew"
    if src_hb.is_dir():
        for hb_file in src_hb.glob("*.json"):
            shutil.copy2(hb_file, dist_hb / hb_file.name)

    for sub in ("saves", "pdfs", "roll20", "portraits"):
        sub_dir = DIST_APP_DIR / "characters" / sub
        sub_dir.mkdir(parents=True, exist_ok=True)
        (sub_dir / ".gitkeep").touch()

    exe_out = DIST_APP_DIR / "Aurora 2024.exe"
    print(f"[PyInstaller] Standalone portable build ready at: {exe_out}")


if __name__ == "__main__":
    build_lightweight_launcher()
    build_standalone_pyinstaller()
