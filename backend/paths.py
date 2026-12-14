"""
Centralized path resolver for Aurora 2024.
Supports normal Python source execution AND frozen PyInstaller (.exe) execution
(--onedir and --onefile) while keeping `characters/` and `data/` writable next to the .exe.
"""
from __future__ import annotations

import sys
from pathlib import Path

IS_FROZEN: bool = bool(getattr(sys, "frozen", False))

if IS_FROZEN:
    APP_DIR: Path = Path(sys.executable).resolve().parent
    BUNDLE_DIR: Path = Path(getattr(sys, "_MEIPASS", APP_DIR)).resolve()
else:
    APP_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = APP_DIR

# Writable user directories always live alongside the executable / project root
USER_DATA_DIR: Path = APP_DIR / "data"
USER_HOMEBREW_DIR: Path = USER_DATA_DIR / "homebrew"
CHARACTERS_ROOT: Path = APP_DIR / "characters"

# Bundled read-only or external assets (prefer external next to .exe if present, else bundled _MEIPASS)
FRONTEND_DIR: Path = (
    APP_DIR / "frontend"
    if (APP_DIR / "frontend" / "index.html").is_file()
    else BUNDLE_DIR / "frontend"
)

IMAGES_ROOT: Path = (
    APP_DIR / "images"
    if (APP_DIR / "images" / "portraits").is_dir()
    else BUNDLE_DIR / "images"
)

ICON_PATH: Path = (
    APP_DIR / "images" / "aurora2024.ico"
    if (APP_DIR / "images" / "aurora2024.ico").is_file()
    else BUNDLE_DIR / "images" / "aurora2024.ico"
)


def get_compendium_read_path() -> Path:
    user_comp = USER_DATA_DIR / "compendium_2024.json"
    if user_comp.is_file():
        return user_comp
    return BUNDLE_DIR / "data" / "compendium_2024.json"


def get_r20_defaults_path() -> Path:
    user_def = USER_DATA_DIR / "roll20_2024_defaults.json"
    if user_def.is_file():
        return user_def
    return BUNDLE_DIR / "data" / "roll20_2024_defaults.json"
