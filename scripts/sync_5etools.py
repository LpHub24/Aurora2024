"""
Synchronizes D&D 5e (2024 / 5.5e, 2014 / 5e Classic, and 5e.tools Homebrew)
into a structured local compendium (data/compendium_2024.json) with explicit
content divisions: "2024", "2014", and "homebrew".
"""
from __future__ import annotations

import copy
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE_URL = "https://raw.githubusercontent.com/5etools-mirror-3/5etools-src/main/data/"
HOMEBREW_BASE_URL = "https://raw.githubusercontent.com/TheGiddyLimit/homebrew/master/"
DDB_DROPS_REL_PATH = "collection/D&D Beyond; D&D Beyond Drops.json"

ROOT_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
DATA_DIR = ROOT_DIR / "data"
RAW_CACHE_DIR = DATA_DIR / "raw_cache"
USER_HOMEBREW_DIR = DATA_DIR / "homebrew"

# ---------------------------------------------------------------------------
# DIVISION 1: Official & Partnered 2024+ (5.5e) Sources
# ---------------------------------------------------------------------------
SOURCES_2024_META: dict[str, dict[str, Any]] = {
    "XPHB": {"name": "Player's Handbook (2024)", "division": "2024", "group": "Core 2024", "defaultEnabled": True, "published": "2024-09-17"},
    "XDMG": {"name": "Dungeon Master's Guide (2024)", "division": "2024", "group": "Core 2024", "defaultEnabled": True, "published": "2024-11-12"},
    "XMM": {"name": "Monster Manual (2025)", "division": "2024", "group": "Core 2024", "defaultEnabled": True, "published": "2025-02-18"},
    "DnDBeyondDrops": {"name": "D&D Beyond Drops", "division": "2024", "group": "D&D Beyond Oficial / Drops", "defaultEnabled": True, "published": "2026-11-05"},
    "FRHoF": {"name": "Forgotten Realms: Heroes of Faerûn", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "FRAiF": {"name": "Forgotten Realms: Adventures in Faerûn", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "EFA": {"name": "Eberron: Forge of the Artificer", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-12-09"},
    "ABH": {"name": "Astarion's Book of Hungers", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "LFL": {"name": "Lorwyn: First Light", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-18"},
    "NF": {"name": "Netheril's Fall", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "RHW": {"name": "Ravenloft: The Horrors Within", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-06-16"},
    "AU": {"name": "Arcana Unleashed", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-09-15"},
    "HFLotT": {"name": "Heroes' Feast: Legends of the Table", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-09-15"},
    "PL": {"name": "Project Lamordia", "division": "2024", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-10-13"},
    "WoW": {"name": "World of Warcraft (Partnered 2024)", "division": "2024", "group": "Partnered / Terceros 2024", "defaultEnabled": False, "published": "2026-11-17"},
}

# ---------------------------------------------------------------------------
# DIVISION 2: Official 2014 (5e Classic) Core, Supplements, Settings & Extras
# ---------------------------------------------------------------------------
CORE_2014_DEFAULT_ON = {
    "PHB", "DMG", "XGE", "TCE", "FTD", "MPMM", "SCAG", "ERLW", "EGW",
    "MOT", "VRGR", "SCC", "AAG", "BGG", "BMT", "DSotDQ", "GGR", "AI",
    "VGM", "MTF", "EEPC", "SatO",
}

FALLBACK_2014_NAMES: dict[str, tuple[str, str, str]] = {
    "EEPC": ("Elemental Evil Player's Companion", "Suplementos 2014", "2015-03-10"),
    "EET": ("Elemental Evil: Trinkets", "Suplementos 2014", "2015-03-10"),
    "TftYP": ("Tales from the Yawning Portal", "Aventuras 2014", "2017-04-04"),
    "RoTOS": ("The Rise of Tiamat Online Supplement", "Aventuras 2014", "2014-11-04"),
    "HAT-LMI": ("Honor Among Thieves: Legendary Magic Items", "Extras 2014", "2023-03-28"),
    "MCV2DC": ("Monstrous Compendium Vol. 2: Dragonlance Creatures", "Suplementos 2014", "2022-12-06"),
    "UATheMysticClass": ("Unearthed Arcana: The Mystic Class", "Unearthed Arcana / Playtest (2014)", "2017-03-13"),
    "PSA": ("Plane Shift: Amonkhet", "Plane Shift / MTG (2014)", "2017-07-06"),
    "PSD": ("Plane Shift: Dominaria", "Plane Shift / MTG (2014)", "2018-07-31"),
    "PSI": ("Plane Shift: Innistrad", "Plane Shift / MTG (2014)", "2016-07-12"),
    "PSK": ("Plane Shift: Kaladesh", "Plane Shift / MTG (2014)", "2017-02-16"),
    "PSX": ("Plane Shift: Ixalan", "Plane Shift / MTG (2014)", "2018-01-09"),
    "PSZ": ("Plane Shift: Zendikar", "Plane Shift / MTG (2014)", "2016-04-27"),
}

# ---------------------------------------------------------------------------
# DIVISION 3: Curated 5e.tools Homebrew Packs + Local User Homebrew (data/homebrew/*.json)
# ---------------------------------------------------------------------------
CURATED_HOMEBREW_PACKS: list[dict[str, Any]] = [
    {
        "relPath": "class/Matthew Mercer; Blood Hunter (2022).json",
        "cacheName": "homebrew__BloodHunter2022.json",
        "group": "Homebrew Destacado (Clases)",
        "defaultEnabled": True,
    },
    {
        "relPath": "collection/Darrington Press; Tal'Dorei Campaign Setting Reborn.json",
        "cacheName": "homebrew__TalDoreiReborn.json",
        "group": "Homebrew Destacado (Escenarios)",
        "defaultEnabled": True,
    },
    {
        "relPath": "class/MCDM Productions; The Illrigger Revised.json",
        "cacheName": "homebrew__IllriggerRevised.json",
        "group": "Homebrew Destacado (Clases)",
        "defaultEnabled": True,
    },
    {
        "relPath": "collection/Keith Baker; Exploring Eberron - 2024.json",
        "cacheName": "homebrew__ExploringEberron24.json",
        "group": "Homebrew Destacado (Escenarios)",
        "defaultEnabled": True,
    },
    {
        "relPath": "collection/Hit Point Press; Humblewood Campaign Setting.json",
        "cacheName": "homebrew__Humblewood.json",
        "group": "Homebrew Destacado (Escenarios)",
        "defaultEnabled": True,
    },
    {
        "relPath": "class/KibblesTasty; Psion.json",
        "cacheName": "homebrew__KibblesPsion.json",
        "group": "Homebrew Destacado (Clases)",
        "defaultEnabled": True,
    },
    {
        "relPath": "class/Benjamin Huffman; The Pugilist - 2024.json",
        "cacheName": "homebrew__Pugilist2024.json",
        "group": "Homebrew Destacado (Clases)",
        "defaultEnabled": True,
    },
    {
        "relPath": "collection/Griffin Macaulay; The Griffon's Saddlebag, Book 1 - 2024.json",
        "cacheName": "homebrew__GriffonsSaddlebag1.json",
        "group": "Homebrew Destacado (Objetos y Subclases)",
        "defaultEnabled": True,
    },
]

DMG_TYPES = {
    "A": "Acid",
    "B": "Bludgeoning",
    "C": "Cold",
    "F": "Fire",
    "O": "Force",
    "L": "Lightning",
    "N": "Necrotic",
    "P": "Piercing",
    "I": "Poison",
    "Y": "Psychic",
    "R": "Radiant",
    "S": "Slashing",
    "T": "Thunder",
}

SCHOOL_NAMES = {
    "A": "Abjuration",
    "C": "Conjuration",
    "D": "Divination",
    "E": "Enchantment",
    "V": "Evocation",
    "I": "Illusion",
    "N": "Necromancy",
    "T": "Transmutation",
    "P": "Psionic",
}

PROP_NAMES = {
    "A": "Ammunition",
    "AF": "Ammunition (Firearm)",
    "F": "Finesse",
    "H": "Heavy",
    "L": "Light",
    "LD": "Loading",
    "R": "Reach",
    "RLD": "Reload",
    "S": "Special",
    "T": "Thrown",
    "2H": "Two-Handed",
    "V": "Versatile",
}

WEAPON_MASTERY_PROGRESSION_2024: dict[str, list[int]] = {
    "Barbarian": [2, 2, 2, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4],
    "Fighter": [3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6],
    "Paladin": [2] * 20,
    "Ranger": [2] * 20,
    "Rogue": [2] * 20,
    "Death Knight": [2] * 20,
    "Demon Hunter": [2] * 20,
    "Hunter": [2] * 20,
    "Warrior": [3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6],
}

FULL_CASTER_SLOTS = [
    [2, 0, 0, 0, 0, 0, 0, 0, 0],
    [3, 0, 0, 0, 0, 0, 0, 0, 0],
    [4, 2, 0, 0, 0, 0, 0, 0, 0],
    [4, 3, 0, 0, 0, 0, 0, 0, 0],
    [4, 3, 2, 0, 0, 0, 0, 0, 0],
    [4, 3, 3, 0, 0, 0, 0, 0, 0],
    [4, 3, 3, 1, 0, 0, 0, 0, 0],
    [4, 3, 3, 2, 0, 0, 0, 0, 0],
    [4, 3, 3, 3, 1, 0, 0, 0, 0],
    [4, 3, 3, 3, 2, 0, 0, 0, 0],
    [4, 3, 3, 3, 2, 1, 0, 0, 0],
    [4, 3, 3, 3, 2, 1, 0, 0, 0],
    [4, 3, 3, 3, 2, 1, 1, 0, 0],
    [4, 3, 3, 3, 2, 1, 1, 0, 0],
    [4, 3, 3, 3, 2, 1, 1, 1, 0],
    [4, 3, 3, 3, 2, 1, 1, 1, 0],
    [4, 3, 3, 3, 2, 1, 1, 1, 1],
    [4, 3, 3, 3, 3, 1, 1, 1, 1],
    [4, 3, 3, 3, 3, 2, 1, 1, 1],
    [4, 3, 3, 3, 3, 2, 2, 1, 1],
]

HALF_CASTER_SLOTS = [
    [2, 0, 0, 0, 0],
    [2, 0, 0, 0, 0],
    [3, 0, 0, 0, 0],
    [3, 0, 0, 0, 0],
    [4, 2, 0, 0, 0],
    [4, 2, 0, 0, 0],
    [4, 3, 0, 0, 0],
    [4, 3, 0, 0, 0],
    [4, 3, 2, 0, 0],
    [4, 3, 2, 0, 0],
    [4, 3, 3, 0, 0],
    [4, 3, 3, 0, 0],
    [4, 3, 3, 1, 0],
    [4, 3, 3, 1, 0],
    [4, 3, 3, 2, 0],
    [4, 3, 3, 2, 0],
    [4, 3, 3, 3, 1],
    [4, 3, 3, 3, 1],
    [4, 3, 3, 3, 2],
    [4, 3, 3, 3, 2],
]

HALF_CASTER_2014_SLOTS = [
    [0, 0, 0, 0, 0],
    [2, 0, 0, 0, 0],
    [3, 0, 0, 0, 0],
    [3, 0, 0, 0, 0],
    [4, 2, 0, 0, 0],
    [4, 2, 0, 0, 0],
    [4, 3, 0, 0, 0],
    [4, 3, 0, 0, 0],
    [4, 3, 2, 0, 0],
    [4, 3, 2, 0, 0],
    [4, 3, 3, 0, 0],
    [4, 3, 3, 0, 0],
    [4, 3, 3, 1, 0],
    [4, 3, 3, 1, 0],
    [4, 3, 3, 2, 0],
    [4, 3, 3, 2, 0],
    [4, 3, 3, 3, 1],
    [4, 3, 3, 3, 1],
    [4, 3, 3, 3, 2],
    [4, 3, 3, 3, 2],
]

THIRD_CASTER_SLOTS = [
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [2, 0, 0, 0],
    [3, 0, 0, 0],
    [3, 0, 0, 0],
    [3, 0, 0, 0],
    [4, 2, 0, 0],
    [4, 2, 0, 0],
    [4, 2, 0, 0],
    [4, 3, 0, 0],
    [4, 3, 0, 0],
    [4, 3, 0, 0],
    [4, 3, 2, 0],
    [4, 3, 2, 0],
    [4, 3, 2, 0],
    [4, 3, 3, 0],
    [4, 3, 3, 0],
    [4, 3, 3, 0],
    [4, 3, 3, 1],
    [4, 3, 3, 1],
]

PACT_CASTER_SLOTS = [
    {"slots": 1, "level": 1},
    {"slots": 2, "level": 1},
    {"slots": 2, "level": 2},
    {"slots": 2, "level": 2},
    {"slots": 2, "level": 3},
    {"slots": 2, "level": 3},
    {"slots": 2, "level": 4},
    {"slots": 2, "level": 4},
    {"slots": 2, "level": 5},
    {"slots": 2, "level": 5},
    {"slots": 3, "level": 5},
    {"slots": 3, "level": 5},
    {"slots": 3, "level": 5},
    {"slots": 3, "level": 5},
    {"slots": 3, "level": 5},
    {"slots": 3, "level": 5},
    {"slots": 4, "level": 5},
    {"slots": 4, "level": 5},
    {"slots": 4, "level": 5},
    {"slots": 4, "level": 5},
]


def fetch_json(rel_path: str, force_refresh: bool = False) -> Any:
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = RAW_CACHE_DIR / rel_path.replace("/", "__")
    if cache_file.exists() and not force_refresh:
        return json.loads(cache_file.read_text(encoding="utf-8"))
    url = BASE_URL + rel_path
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Aurora2024-CompendiumSync/2.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
        cache_file.write_text(raw, encoding="utf-8")
        return json.loads(raw)
    except Exception:
        if cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))
        raise


def fetch_homebrew_rel(rel_path: str, cache_name: str, force_refresh: bool = False) -> dict[str, Any]:
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = RAW_CACHE_DIR / cache_name
    if cache_file.exists() and not force_refresh:
        return json.loads(cache_file.read_text(encoding="utf-8"))
    encoded = urllib.parse.quote(rel_path)
    url = HOMEBREW_BASE_URL + encoded
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Aurora2024-CompendiumSync/2.0"})
        with urllib.request.urlopen(req, timeout=35) as resp:
            raw = resp.read().decode("utf-8")
        cache_file.write_text(raw, encoding="utf-8")
        return json.loads(raw)
    except Exception as exc:
        if cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))
        print(f"  [Warn] Could not fetch homebrew {rel_path}: {exc}")
        return {}


def fetch_ddb_drops_json(force_refresh: bool = False) -> dict[str, Any]:
    return fetch_homebrew_rel(DDB_DROPS_REL_PATH, "homebrew__DnDBeyondDrops.json", force_refresh)


TAG_RE = re.compile(r"\{@([a-zA-Z0-9_]+)\s+([^{}]+)\}")


def strip_5e_tags(text: str) -> str:
    """Convert 5etools {@tag ...} syntax into clean human-readable text."""
    if not isinstance(text, str):
        return str(text)

    def repl(match: re.Match[str]) -> str:
        tag = match.group(1).lower()
        body = match.group(2)
        parts = body.split("|")
        if tag == "dc":
            return f"DC {parts[0]}"
        if tag == "hit":
            val = parts[0].strip()
            return f"+{val}" if not val.startswith(("+", "-")) else val
        if tag in ("damage", "dice", "d20", "scaledice", "scaledamage"):
            if tag in ("scaledice", "scaledamage") and len(parts) >= 3:
                return parts[-1]
            return parts[0]
        if tag == "filter":
            return parts[0]
        if tag == "recharge":
            return f"(Recharge {parts[0]}-6)" if parts[0] else "(Recharge 6)"
        if len(parts) >= 3 and parts[2].strip():
            return parts[2].strip()
        return parts[0].strip()

    prev = None
    cur = text
    guard = 0
    while prev != cur and guard < 10:
        prev = cur
        guard += 1
        cur = TAG_RE.sub(repl, cur)
    return cur


def make_id(name: str, source: str) -> str:
    return f"{name.strip().lower()}|{source.strip().lower()}"


def normalize_mastery_progression(
    raw_prog: Any,
    cls_name: str,
    division: str,
    has_wm_feature: bool = False,
) -> list[int]:
    if isinstance(raw_prog, list) and len(raw_prog) == 20 and any(x > 0 for x in raw_prog):
        return [int(x or 0) for x in raw_prog]
    if isinstance(raw_prog, dict) and raw_prog:
        thresholds = sorted((int(k), int(v)) for k, v in raw_prog.items() if str(k).isdigit())
        arr = [0] * 20
        cur = 0
        for lv in range(1, 21):
            for tk, tv in thresholds:
                if lv >= tk:
                    cur = int(tv or 0)
            arr[lv - 1] = cur
        return arr
    # Only apply 2024 default Weapon Mastery progression to 2024 classes (or classes with explicit Weapon Mastery feature)
    if division == "2024" and cls_name in WEAPON_MASTERY_PROGRESSION_2024:
        return list(WEAPON_MASTERY_PROGRESSION_2024[cls_name])
    if has_wm_feature:
        return list(WEAPON_MASTERY_PROGRESSION_2024.get(cls_name, [2] * 20))
    return [0] * 20


class SourceRegistry:
    """Tracks all official 2024, official 2014, and Homebrew sources and assigns clean divisions."""

    def __init__(self, force_refresh: bool = False) -> None:
        self.meta: dict[str, dict[str, Any]] = {}
        self.used_codes: set[str] = set()

        # 1. Seed 2024 sources
        for code, info in SOURCES_2024_META.items():
            self.meta[code] = dict(info)

        # 2. Load official books.json & adventures.json for 2014 / 2024 classification
        group_labels_2014 = {
            "core": "Core 2014",
            "supplement": "Suplementos 2014",
            "supplement-alt": "Suplementos Alternativos / Terceros (2014)",
            "setting": "Escenarios de Campaña 2014",
            "setting-alt": "Plane Shift / Escenarios Alt. (2014)",
            "organized-play": "Adventurers League (2014)",
            "other": "Extras Oficiales (2014)",
            "recipe": "Extras Oficiales (2014)",
            "screen": "Extras Oficiales (2014)",
        }

        try:
            books_data = fetch_json("books.json", force_refresh)
            for b in books_data.get("book", []):
                src = b.get("source") or b.get("id")
                if not src or src in self.meta:
                    continue
                pub = b.get("published") or "2014-08-19"
                b_id = b.get("id", src)
                is_2024 = b.get("edition") == "one" or pub >= "2024-09-01"
                is_wow = src in ("WoW", "ICC") or "world of warcraft" in b.get("name", "").lower()
                if is_2024:
                    self.meta[src] = {
                        "name": b.get("name", src),
                        "division": "2024",
                        "group": "Partnered / Terceros 2024" if is_wow else "Suplementos 2025+",
                        "defaultEnabled": not is_wow,
                        "published": pub,
                    }
                else:
                    grp = group_labels_2014.get(b.get("group", ""), "Suplementos 2014")
                    self.meta[src] = {
                        "name": b.get("name", src),
                        "division": "2014",
                        "group": grp,
                        "defaultEnabled": src in CORE_2014_DEFAULT_ON,
                        "published": pub,
                    }
                # Also alias hyphenless Plane Shift IDs (PS-A -> PSA)
                compact_id = b_id.replace("-", "")
                if compact_id != src and compact_id not in self.meta:
                    self.meta[compact_id] = dict(self.meta[src])
        except Exception as exc:
            print(f"  [Warn] books.json load fallback: {exc}")

        try:
            adv_data = fetch_json("adventures.json", force_refresh)
            for a in adv_data.get("adventure", []):
                src = a.get("source") or a.get("id")
                if not src or src in self.meta:
                    continue
                pub = a.get("published") or "2014-08-19"
                is_2024 = a.get("edition") == "one" or pub >= "2024-09-01"
                is_wow_adv = src in ("WoW", "ICC") or "world of warcraft" in a.get("name", "").lower()
                self.meta[src] = {
                    "name": a.get("name", src),
                    "division": "2024" if is_2024 else "2014",
                    "group": "Aventuras 2024+" if is_2024 else "Aventuras 2014",
                    "defaultEnabled": (src in CORE_2014_DEFAULT_ON or is_2024) and not is_wow_adv,
                    "published": pub,
                }
        except Exception as exc:
            print(f"  [Warn] adventures.json load fallback: {exc}")

        for code, (nm, grp, pub) in FALLBACK_2014_NAMES.items():
            if code not in self.meta:
                self.meta[code] = {
                    "name": nm,
                    "division": "2014",
                    "group": grp,
                    "defaultEnabled": code in CORE_2014_DEFAULT_ON,
                    "published": pub,
                }

    def register_homebrew_doc(
        self,
        doc: dict[str, Any],
        default_group: str = "Homebrew Personalizado",
        default_enabled: bool = True,
        fallback_name: str = "Homebrew",
        local_filename: str | None = None,
    ) -> set[str]:
        registered: set[str] = set()
        for s in doc.get("_meta", {}).get("sources", []):
            code = (s.get("json") or "").strip()
            if not code:
                continue
            authors = ", ".join(s.get("authors") or [])
            full_name = s.get("full") or code
            if authors and authors.lower() not in full_name.lower():
                display_name = f"{full_name} ({authors})"
            else:
                display_name = full_name
            self.meta[code] = {
                "name": display_name,
                "division": "homebrew",
                "group": default_group,
                "defaultEnabled": default_enabled,
                "published": s.get("version") or "Homebrew",
                "isCustomFile": bool(local_filename),
                "filename": local_filename or "",
            }
            registered.add(code)

        # Fallback if a custom homebrew file omitted _meta.sources
        if not registered:
            for key, val in doc.items():
                if key.startswith("_") or not isinstance(val, list):
                    continue
                for entry in val:
                    if isinstance(entry, dict) and entry.get("source"):
                        code = str(entry["source"]).strip()
                        if code not in self.meta:
                            self.meta[code] = {
                                "name": f"{fallback_name} ({code})",
                                "division": "homebrew",
                                "group": default_group,
                                "defaultEnabled": default_enabled,
                                "published": "Homebrew",
                                "isCustomFile": bool(local_filename),
                                "filename": local_filename or "",
                            }
                        registered.add(code)
        return registered

    def get_division(self, src: str, is_homebrew_origin: bool = False) -> str:
        if not src:
            return "homebrew" if is_homebrew_origin else "2014"
        if src in self.meta:
            return self.meta[src]["division"]
        div = "homebrew" if is_homebrew_origin else ("2014")
        self.meta[src] = {
            "name": src,
            "division": div,
            "group": "Homebrew Personalizado" if div == "homebrew" else "Extras 2014",
            "defaultEnabled": div == "homebrew",
            "published": "Homebrew" if div == "homebrew" else "2014",
        }
        return div

    def mark_used(self, src: str, is_homebrew_origin: bool = False) -> str:
        div = self.get_division(src, is_homebrew_origin=is_homebrew_origin)
        if src:
            self.used_codes.add(src)
        return div

    def export_sources_list(self) -> list[dict[str, Any]]:
        div_order = {"2024": 0, "2014": 1, "homebrew": 2}
        out = []
        for code in self.used_codes:
            info = self.meta.get(code)
            if not info:
                continue
            out.append({"id": code, **info})
        out.sort(
            key=lambda s: (
                div_order.get(s["division"], 9),
                0 if s.get("id") in ("XPHB", "XDMG", "PHB", "DMG", "XGE", "TCE") else 1,
                0 if s.get("defaultEnabled") else 1,
                s.get("group", ""),
                s.get("name", ""),
            )
        )
        return out


def load_all_homebrew_bundles(
    registry: SourceRegistry, force_refresh: bool = False
) -> list[tuple[dict[str, Any], set[str]]]:
    """Loads curated 5e.tools Homebrew packs AND any local .json files inside data/homebrew/."""
    USER_HOMEBREW_DIR.mkdir(parents=True, exist_ok=True)
    bundles: list[tuple[dict[str, Any], set[str]]] = []

    for pack in CURATED_HOMEBREW_PACKS:
        doc = fetch_homebrew_rel(pack["relPath"], pack["cacheName"], force_refresh=force_refresh)
        if doc:
            codes = registry.register_homebrew_doc(
                doc,
                default_group=pack["group"],
                default_enabled=pack["defaultEnabled"],
                fallback_name=Path(pack["relPath"]).stem,
            )
            bundles.append((doc, codes))

    for custom_file in sorted(USER_HOMEBREW_DIR.glob("*.json"), key=lambda p: p.name.lower()):
        try:
            doc = json.loads(custom_file.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                codes = registry.register_homebrew_doc(
                    doc,
                    default_group="Homebrew Instalado / Personalizado",
                    default_enabled=True,
                    fallback_name=custom_file.stem,
                    local_filename=custom_file.name,
                )
                bundles.append((doc, codes))
        except Exception as exc:
            print(f"  [Warn] Skipping invalid homebrew JSON {custom_file.name}: {exc}")

    return bundles


def resolve_generic_copy(
    obj: dict[str, Any],
    lookup: dict[tuple[str, str], dict[str, Any]],
    depth: int = 0,
) -> dict[str, Any]:
    if "_copy" not in obj or depth > 6:
        return obj
    cp = obj["_copy"]
    base = lookup.get((cp.get("name", ""), cp.get("source", "")))
    if not base:
        return obj
    base_resolved = resolve_generic_copy(base, lookup, depth + 1)
    merged = copy.deepcopy(base_resolved)
    for k, v in obj.items():
        if k != "_copy":
            merged[k] = v

    mod_entries = cp.get("_mod", {}).get("entries")
    if mod_entries and isinstance(merged.get("entries"), list):
        ents = list(merged["entries"])
        mods = mod_entries if isinstance(mod_entries, list) else [mod_entries]
        for m in mods:
            if not isinstance(m, dict):
                continue
            mode = m.get("mode")
            if mode == "appendArr":
                items = m.get("items")
                if isinstance(items, list):
                    ents.extend(items)
                elif items:
                    ents.append(items)
            elif mode == "replaceArr":
                target_name = m.get("replace")
                if isinstance(target_name, dict):
                    target_name = target_name.get("name")
                items = m.get("items")
                if items is not None:
                    new_ents = []
                    for e in ents:
                        if isinstance(e, dict) and e.get("name") == target_name:
                            if isinstance(items, list):
                                new_ents.extend(items)
                            else:
                                new_ents.append(items)
                        else:
                            new_ents.append(e)
                    ents = new_ents
            elif mode == "removeArr":
                names_rm = m.get("names")
                rm_set = {names_rm} if isinstance(names_rm, str) else set(names_rm or [])
                ents = [e for e in ents if not (isinstance(e, dict) and e.get("name") in rm_set)]
        merged["entries"] = ents
    return merged


def parse_ability_array(raw_ability: Any) -> dict[str, Any]:
    """Extracts 2014 / Homebrew racial Ability Score Increases (fixed + flexible choices)."""
    fixed: dict[str, int] = {}
    choices: list[dict[str, Any]] = []
    if not isinstance(raw_ability, list) or not raw_ability:
        return {"fixed": fixed, "choices": choices, "summary": ""}

    # Take first primary ability block (standard 5e racial ASI block)
    ab0 = raw_ability[0] if isinstance(raw_ability[0], dict) else {}
    for k, v in ab0.items():
        if k in ("str", "dex", "con", "int", "wis", "cha") and isinstance(v, int):
            fixed[k] = fixed.get(k, 0) + v
        elif k == "choose" and isinstance(v, dict):
            choices.append({
                "from": v.get("from", ["str", "dex", "con", "int", "wis", "cha"]),
                "count": int(v.get("count", 1)),
                "amount": int(v.get("amount", 1)),
            })

    parts = [f"{k.upper()} {'+' if v >= 0 else ''}{v}" for k, v in fixed.items() if v != 0]
    for ch in choices:
        parts.append(f"+{ch['amount']} a {ch['count']} caract.")
    return {"fixed": fixed, "choices": choices, "summary": ", ".join(parts)}


def merge_race_and_subrace(base_r: dict[str, Any], sr: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base_r)
    sr_name = (sr.get("name") or "").strip()
    if sr_name:
        merged["name"] = f"{base_r['name']} ({sr_name})"
    if sr.get("source"):
        merged["source"] = sr["source"]
    if sr.get("page"):
        merged["page"] = sr["page"]

    ow = sr.get("overwrite") or {}
    for scalar_k in ("speed", "darkvision", "size", "creatureTypes"):
        if scalar_k in sr and sr[scalar_k] is not None:
            merged[scalar_k] = sr[scalar_k]

    for list_k in (
        "ability",
        "skillProficiencies",
        "toolProficiencies",
        "weaponProficiencies",
        "additionalSpells",
        "resist",
        "feats",
    ):
        if list_k in sr and sr[list_k]:
            if ow.get(list_k):
                merged[list_k] = copy.deepcopy(sr[list_k])
            else:
                merged[list_k] = list(merged.get(list_k) or []) + copy.deepcopy(sr[list_k])

    # Merge entries, handling data.overwrite on named traits
    base_entries = copy.deepcopy(list(base_r.get("entries") or []))
    for sr_e in sr.get("entries") or []:
        ow_target = sr_e.get("data", {}).get("overwrite") if isinstance(sr_e, dict) else None
        if ow_target:
            replaced = False
            for idx, be in enumerate(base_entries):
                if isinstance(be, dict) and be.get("name") == ow_target:
                    base_entries[idx] = sr_e
                    replaced = True
                    break
            if not replaced:
                base_entries.append(sr_e)
        else:
            base_entries.append(sr_e)
    merged["entries"] = base_entries
    return merged


def parse_species(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    data = fetch_json("races.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    hb_races: list[dict[str, Any]] = []
    hb_subraces: list[dict[str, Any]] = []
    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        hb_races.extend(doc.get("race", []))
        hb_subraces.extend(doc.get("subrace", []))

    raw_races = list(data.get("race", [])) + list(ddb.get("race", [])) + hb_races
    raw_subraces = list(data.get("subrace", [])) + list(ddb.get("subrace", [])) + hb_subraces

    race_lookup = {(x.get("name", ""), x.get("source", "")): x for x in raw_races if isinstance(x, dict)}
    resolved_races = [resolve_generic_copy(r, race_lookup) for r in raw_races if isinstance(r, dict) and r.get("name")]

    subrace_lookup = {
        (x.get("name", ""), x.get("raceName", ""), x.get("raceSource", ""), x.get("source", "")): x
        for x in raw_subraces
        if isinstance(x, dict)
    }

    subraces_by_parent: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for sr in raw_subraces:
        if not isinstance(sr, dict) or not sr.get("raceName"):
            continue
        if "_copy" in sr:
            cp = sr["_copy"]
            base_sr = subrace_lookup.get(
                (cp.get("name", ""), cp.get("raceName", ""), cp.get("raceSource", ""), cp.get("source", ""))
            )
            if base_sr:
                tmp = copy.deepcopy(base_sr)
                for k, v in sr.items():
                    if k != "_copy":
                        tmp[k] = v
                sr = tmp
        p_key = (sr.get("raceName", ""), sr.get("raceSource") or "PHB")
        subraces_by_parent.setdefault(p_key, []).append(sr)

    expanded_races: list[dict[str, Any]] = []
    for r in resolved_races:
        p_key = (r["name"], r.get("source", "PHB"))
        matching_srs = subraces_by_parent.get(p_key, [])
        if matching_srs:
            for sr in matching_srs:
                expanded_races.append(merge_race_and_subrace(r, sr))
        else:
            expanded_races.append(r)

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for r in expanded_races:
        r_name = (r.get("name") or "").strip()
        r_src = (r.get("source") or "PHB").strip()
        if not r_name or r_name.lower().startswith("Lineage;".lower()):
            continue
        # Skip NPC-only DMG monster traits templates that lack player entries
        if r_src == "DMG" and "NPC" in r_name:
            continue

        sp_id = make_id(r_name, r_src)
        if sp_id in seen_ids:
            continue
        seen_ids.add(sp_id)

        is_hb = r_src in hb_codes
        division = registry.mark_used(r_src, is_homebrew_origin=is_hb)

        speed_raw = r.get("speed", 30)
        if isinstance(speed_raw, dict):
            walk_speed = speed_raw.get("walk", 30)
            other_speeds = {k: v for k, v in speed_raw.items() if k != "walk" and isinstance(v, (int, float))}
        elif isinstance(speed_raw, (int, float)):
            walk_speed = int(speed_raw)
            other_speeds = {}
        else:
            walk_speed = 30
            other_speeds = {}

        lineages = []
        for sp_block in r.get("additionalSpells", []):
            if isinstance(sp_block, dict) and sp_block.get("name"):
                lineages.append({
                    "name": sp_block["name"],
                    "ability": sp_block.get("ability"),
                    "known": sp_block.get("known"),
                    "innate": sp_block.get("innate"),
                    "prepared": sp_block.get("prepared"),
                })

        ancestry_options: list[str] = []
        if r_name.startswith("Dragonborn") and r_src in ("XPHB", "PHB"):
            ancestry_options = [
                "Black (Acid)", "Blue (Lightning)", "Brass (Fire)", "Bronze (Lightning)", "Copper (Acid)",
                "Gold (Fire)", "Green (Poison)", "Red (Fire)", "Silver (Cold)", "White (Cold)",
            ]
        elif r_name == "Goliath" and r_src == "XPHB":
            ancestry_options = [
                "Cloud's Jaunt (Cloud Giant)",
                "Fire's Burn (Fire Giant)",
                "Frost's Chill (Frost Giant)",
                "Hill's Tumble (Hill Giant)",
                "Stone's Endurance (Stone Giant)",
                "Storm's Thunder (Storm Giant)",
            ]

        grants_origin_feat = r_name == "Human" and r_src == "XPHB"
        grants_any_feat = any(
            isinstance(fo, dict) and fo.get("any")
            for fo in (r.get("feats") or [])
        )
        racial_asi = parse_ability_array(r.get("ability"))

        out.append({
            "id": sp_id,
            "name": r_name,
            "source": r_src,
            "division": division,
            "page": r.get("page"),
            "creatureTypes": r.get("creatureTypes", ["humanoid"]),
            "sizes": r.get("size", ["M"]),
            "speed": walk_speed,
            "otherSpeeds": other_speeds,
            "darkvision": r.get("darkvision", 0),
            "resist": r.get("resist", []),
            "racialAsi": racial_asi,
            "skillProficiencies": r.get("skillProficiencies", []),
            "toolProficiencies": r.get("toolProficiencies", []),
            "weaponProficiencies": r.get("weaponProficiencies", []),
            "additionalSpells": r.get("additionalSpells", []),
            "grantsOriginFeat": grants_origin_feat,
            "grantsAnyFeat": grants_any_feat,
            "lineages": lineages,
            "ancestryOptions": ancestry_options,
            "entries": r.get("entries", []),
        })

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    out.sort(key=lambda x: (0 if x["source"] == "XPHB" else 1, div_rank.get(x["division"], 9), x["name"]))
    return out


def parse_backgrounds(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    data = fetch_json("backgrounds.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    hb_bgs: list[dict[str, Any]] = []
    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        hb_bgs.extend(doc.get("background", []))

    raw_bgs = list(data.get("background", [])) + list(ddb.get("background", [])) + hb_bgs
    bg_lookup = {(x.get("name", ""), x.get("source", "")): x for x in raw_bgs if isinstance(x, dict)}

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for raw_b in raw_bgs:
        if not isinstance(raw_b, dict) or not raw_b.get("name"):
            continue
        b = resolve_generic_copy(raw_b, bg_lookup)
        b_name = b["name"].strip()
        b_src = (b.get("source") or "PHB").strip()
        if b_name.lower().startswith("variant "):
            # Keep variant backgrounds cleanly named
            pass
        bg_id = make_id(b_name, b_src)
        if bg_id in seen_ids:
            continue
        seen_ids.add(bg_id)

        division = registry.mark_used(b_src, is_homebrew_origin=(b_src in hb_codes))

        has_2024_asi = bool(b.get("ability"))
        allowed_abilities: list[str] = []
        for ab in b.get("ability", []):
            ch = ab.get("choose", {})
            w = ch.get("weighted", {})
            for a in w.get("from", []):
                if a not in allowed_abilities:
                    allowed_abilities.append(a)
            for a in ch.get("from", []):
                if a not in allowed_abilities:
                    allowed_abilities.append(a)
        if not allowed_abilities:
            allowed_abilities = ["str", "dex", "con", "int", "wis", "cha"]

        granted_feats: list[str] = []
        for f_obj in b.get("feats", []):
            if not isinstance(f_obj, dict):
                continue
            for fk, fv in f_obj.items():
                if fk.lower() == "anyfromcategory" and isinstance(fv, dict):
                    cats = fv.get("category", ["O"])
                    cat_code = cats[0] if cats else "O"
                    granted_feats.append(f"anyfromcategory:{cat_code.lower()}")
                elif fv:
                    granted_feats.append(fk.lower())

        skills: list[str] = []
        skill_choices: list[dict[str, Any]] = []
        for sp in b.get("skillProficiencies", []):
            if not isinstance(sp, dict):
                continue
            for k, v in sp.items():
                if k == "choose" and isinstance(v, dict):
                    skill_choices.append(v)
                elif v is True:
                    skills.append(k)

        tools: list[str] = []
        for tp in b.get("toolProficiencies", []):
            if not isinstance(tp, dict):
                continue
            for k, v in tp.items():
                if k == "choose" and isinstance(v, dict):
                    from_list = v.get("from", [])
                    tools.append("Choose: " + ", ".join(str(x) for x in from_list))
                elif k == "anyArtisansTool":
                    tools.append(f"Artisan's Tools ({v})")
                elif k == "musicalInstrument":
                    tools.append(f"Musical Instrument ({v})")
                elif k == "gamingSet":
                    tools.append(f"Gaming Set ({v})")
                elif v is True:
                    tools.append(k)

        out.append({
            "id": bg_id,
            "name": b_name,
            "source": b_src,
            "division": division,
            "has2024Asi": has_2024_asi,
            "page": b.get("page"),
            "allowedAbilities": allowed_abilities,
            "grantedFeats": granted_feats,
            "skills": skills,
            "skillChoices": skill_choices,
            "tools": tools,
            "additionalSpells": b.get("additionalSpells", []),
            "startingEquipment": b.get("startingEquipment", []),
            "entries": b.get("entries", []),
        })

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    out.sort(key=lambda x: (0 if x["source"] == "XPHB" else 1, div_rank.get(x["division"], 9), x["name"]))
    return out


def parse_feats(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    data = fetch_json("feats.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    hb_feats: list[dict[str, Any]] = []
    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        hb_feats.extend(doc.get("feat", []))

    raw_feats = list(data.get("feat", [])) + list(ddb.get("feat", [])) + hb_feats
    feat_lookup = {(x.get("name", ""), x.get("source", "")): x for x in raw_feats if isinstance(x, dict)}

    cat_labels = {
        "O": "Origin",
        "PPact": "Planar Pact (Origin)",
        "G": "General",
        "FS": "Fighting Style",
        "FS:P": "Fighting Style (Paladin)",
        "FS:R": "Fighting Style (Ranger)",
        "EB": "Epic Boon",
        "D": "Dragonmark",
        "DG": "Dark Gift",
    }

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for raw_f in raw_feats:
        if not isinstance(raw_f, dict) or not raw_f.get("name"):
            continue
        f = resolve_generic_copy(raw_f, feat_lookup)
        f_name = f["name"].strip()
        f_src = (f.get("source") or "PHB").strip()
        f_id = make_id(f_name, f_src)
        if f_id in seen_ids:
            continue
        seen_ids.add(f_id)

        division = registry.mark_used(f_src, is_homebrew_origin=(f_src in hb_codes))

        raw_cat = f.get("category")
        cat = raw_cat if raw_cat else "G"
        if raw_cat:
            cat_lbl = cat_labels.get(cat, cat)
        elif division == "homebrew":
            cat_lbl = "General (Homebrew)"
        elif division == "2014":
            cat_lbl = "General (2014)"
        else:
            cat_lbl = "General"

        asi_options: list[str] = []
        asi_amount = 0
        asi_fixed: dict[str, int] = {}
        for ab in f.get("ability", []):
            if not isinstance(ab, dict):
                continue
            if "choose" in ab and isinstance(ab["choose"], dict):
                ch = ab["choose"]
                asi_options = ch.get("from", [])
                asi_amount = int(ch.get("amount", 1))
            else:
                for k, v in ab.items():
                    if k in ("str", "dex", "con", "int", "wis", "cha") and isinstance(v, int):
                        asi_fixed[k] = v

        min_level = 1
        prereq_text_parts = []
        for pr in f.get("prerequisite", []):
            if not isinstance(pr, dict):
                continue
            if "level" in pr:
                lvl_val = pr["level"]
                if isinstance(lvl_val, int):
                    min_level = max(min_level, lvl_val)
                    prereq_text_parts.append(f"Level {lvl_val}+")
                elif isinstance(lvl_val, dict) and "level" in lvl_val:
                    min_level = max(min_level, int(lvl_val["level"]))
                    cls_n = (lvl_val.get("class") or {}).get("name", "")
                    prereq_text_parts.append(f"Level {lvl_val['level']}+ {cls_n}".strip())
            if "race" in pr and isinstance(pr["race"], list):
                r_names = [
                    f"{rx.get('name', '')}" + (f" ({rx['subrace']})" if rx.get("subrace") else "")
                    for rx in pr["race"]
                    if isinstance(rx, dict) and rx.get("name")
                ]
                if r_names:
                    prereq_text_parts.append("Especie: " + " o ".join(r_names))
            if "ability" in pr and isinstance(pr["ability"], list):
                ab_reqs = []
                for a_obj in pr["ability"]:
                    if isinstance(a_obj, dict):
                        for ak, av in a_obj.items():
                            ab_reqs.append(f"{ak.upper()} {av}+")
                if ab_reqs:
                    prereq_text_parts.append(" or ".join(ab_reqs))
            if "spellcasting2020" in pr or "spellcasting" in pr or "spellcastingFeature" in pr:
                prereq_text_parts.append("Spellcasting or Pact Magic")
            if "proficiency" in pr and isinstance(pr["proficiency"], list):
                p_parts = []
                for pobj in pr["proficiency"]:
                    if isinstance(pobj, dict):
                        for pk, pv in pobj.items():
                            p_parts.append(f"{pk}: {pv}")
                if p_parts:
                    prereq_text_parts.append("Proficiency: " + ", ".join(p_parts))
            if "feat" in pr and isinstance(pr["feat"], list):
                feat_names = [x.split("|")[0].title() for x in pr["feat"] if isinstance(x, str)]
                if feat_names:
                    prereq_text_parts.append("Feat: " + ", ".join(feat_names))
            if "other" in pr and isinstance(pr["other"], str):
                prereq_text_parts.append(strip_5e_tags(pr["other"]))
            if "otherSummary" in pr and isinstance(pr["otherSummary"], dict):
                entry_s = pr["otherSummary"].get("entrySummary") or pr["otherSummary"].get("entry", "")
                if entry_s:
                    prereq_text_parts.append(strip_5e_tags(entry_s))
            if "campaign" in pr and isinstance(pr["campaign"], list):
                prereq_text_parts.append("Campaign: " + ", ".join(str(c) for c in pr["campaign"]))
            if "exclusiveFeatCategory" in pr:
                prereq_text_parts.append("Planar Pact (máx. 1)")

        out.append({
            "id": f_id,
            "name": f_name,
            "source": f_src,
            "division": division,
            "page": f.get("page"),
            "category": cat,
            "categoryLabel": cat_lbl,
            "minLevel": min_level,
            "prerequisiteText": "; ".join(prereq_text_parts),
            "repeatable": bool(f.get("repeatable", False)),
            "asiOptions": asi_options,
            "asiAmount": asi_amount,
            "asiFixed": asi_fixed,
            "skillProficiencies": f.get("skillProficiencies", []),
            "toolProficiencies": f.get("toolProficiencies", []),
            "skillToolLanguageProficiencies": f.get("skillToolLanguageProficiencies", []),
            "expertise": f.get("expertise", []),
            "additionalSpells": f.get("additionalSpells", []),
            "entries": f.get("entries", []),
        })

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    out.sort(key=lambda x: (0 if x["source"] == "XPHB" else 1, div_rank.get(x["division"], 9), x["category"], x["name"]))
    return out


def parse_optional_features(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    data = fetch_json("optionalfeatures.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    hb_opts: list[dict[str, Any]] = []
    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        hb_opts.extend(doc.get("optionalfeature", []))

    raw_opts = list(data.get("optionalfeature", [])) + list(ddb.get("optionalfeature", [])) + hb_opts
    opt_lookup = {(x.get("name", ""), x.get("source", "")): x for x in raw_opts if isinstance(x, dict)}

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for raw_o in raw_opts:
        if not isinstance(raw_o, dict) or not raw_o.get("name"):
            continue
        o = resolve_generic_copy(raw_o, opt_lookup)
        o_name = o["name"].strip()
        o_src = (o.get("source") or "PHB").strip()
        o_id = make_id(o_name, o_src)
        if o_id in seen_ids:
            continue
        seen_ids.add(o_id)

        division = registry.mark_used(o_src, is_homebrew_origin=(o_src in hb_codes))

        min_level = 1
        prereq_parts = []
        req_opt_ids: list[str] = []
        for pr in o.get("prerequisite", []):
            if not isinstance(pr, dict):
                continue
            if "level" in pr:
                lv = pr["level"]
                if isinstance(lv, int):
                    min_level = max(min_level, lv)
                    prereq_parts.append(f"Nivel {lv}+")
                elif isinstance(lv, dict) and "level" in lv:
                    min_level = max(min_level, int(lv["level"]))
                    cn = (lv.get("class") or {}).get("name", "")
                    prereq_parts.append(f"Nivel {lv['level']}+ {cn}".strip())
            if "pact" in pr:
                prereq_parts.append(f"Pact of the {pr['pact']}")
            if "patron" in pr:
                prereq_parts.append(f"Patrón: {pr['patron']}")
            if "item" in pr and isinstance(pr["item"], list):
                prereq_parts.append("Objeto: " + ", ".join(str(x) for x in pr["item"]))
            if "spell" in pr and isinstance(pr["spell"], list):
                sp_parts = []
                for s in pr["spell"]:
                    if isinstance(s, str):
                        sp_parts.append(s.split("|")[0].split("#")[0].title())
                    elif isinstance(s, dict):
                        summary = s.get("entrySummary") or s.get("entry") or f"Truco ({s.get('choose', '')})"
                        sp_parts.append(strip_5e_tags(str(summary)))
                if sp_parts:
                    prereq_parts.append("Conjuro: " + ", ".join(sp_parts))
            if "optionalfeature" in pr and isinstance(pr["optionalfeature"], list):
                of_parts = []
                for s in pr["optionalfeature"]:
                    if isinstance(s, str):
                        low_s = s.lower()
                        if "|" not in low_s:
                            low_s = f"{low_s}|{o_src.lower()}"
                        req_opt_ids.append(low_s)
                        of_parts.append(s.split("|")[0].title())
                if of_parts:
                    prereq_parts.append("Requiere: " + ", ".join(of_parts))

        is_repeatable = o_name in ("Lessons of the First Ones", "Agonizing Blast", "Eldritch Spear", "Repelling Blast") or bool(o.get("repeatable"))
        out.append({
            "id": o_id,
            "name": o_name,
            "source": o_src,
            "division": division,
            "featureTypes": o.get("featureType", []),
            "minLevel": min_level,
            "requiredOptionalFeatures": req_opt_ids,
            "repeatable": is_repeatable,
            "prerequisiteText": "; ".join(prereq_parts),
            "additionalSpells": o.get("additionalSpells", []),
            "entries": o.get("entries", []),
        })

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    out.sort(key=lambda x: (x["minLevel"], 0 if x["source"] == "XPHB" else 1, div_rank.get(x["division"], 9), x["name"]))
    return out


def parse_classes(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    idx = fetch_json("class/index.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    all_raw_classes: list[dict[str, Any]] = []
    all_raw_cfs: list[dict[str, Any]] = []
    all_raw_subclasses: list[dict[str, Any]] = []
    all_raw_scfs: list[dict[str, Any]] = []

    for key_name, filename in idx.items():
        if key_name == "sidekick":
            continue
        d = fetch_json(f"class/{filename}", force_refresh)
        all_raw_classes.extend(d.get("class", []))
        all_raw_cfs.extend(d.get("classFeature", []))
        all_raw_subclasses.extend(d.get("subclass", []))
        all_raw_scfs.extend(d.get("subclassFeature", []))

    all_raw_classes.extend(ddb.get("class", []))
    all_raw_cfs.extend(ddb.get("classFeature", []))
    all_raw_subclasses.extend(ddb.get("subclass", []))
    all_raw_scfs.extend(ddb.get("subclassFeature", []))

    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        all_raw_classes.extend(doc.get("class", []))
        all_raw_cfs.extend(doc.get("classFeature", []))
        all_raw_subclasses.extend(doc.get("subclass", []))
        all_raw_scfs.extend(doc.get("subclassFeature", []))

    # Build global lookups for class features and subclass features (defaulting empty classSource -> "PHB")
    cf_lookup_5: dict[tuple[str, str, str, int, str], dict[str, Any]] = {}
    cf_lookup_4: dict[tuple[str, str, str, int], dict[str, Any]] = {}
    for cf in all_raw_cfs:
        if not isinstance(cf, dict) or not cf.get("name"):
            continue
        cf_src = cf.get("source") or cf.get("classSource") or "PHB"
        cls_src = cf.get("classSource") or "PHB"
        lv = int(cf.get("level") or 1)
        k5 = (cf["name"], cf.get("className", ""), cls_src, lv, cf_src)
        cf_lookup_5[k5] = cf
        k4 = (cf["name"], cf.get("className", ""), cls_src, lv)
        if k4 not in cf_lookup_4 or cf_src == cls_src:
            cf_lookup_4[k4] = cf

    scf_lookup: dict[tuple[str, str, str, str, str, int], dict[str, Any]] = {}
    scf_fallback_lookup: dict[tuple[str, str, str, str, int], dict[str, Any]] = {}
    for scf in all_raw_scfs:
        if not isinstance(scf, dict) or not scf.get("name"):
            continue
        cls_src = scf.get("classSource") or "PHB"
        sc_src = scf.get("subclassSource") or scf.get("source") or "PHB"
        lv = int(scf.get("level") or 1)
        key6 = (
            scf["name"],
            scf.get("className", ""),
            cls_src,
            scf.get("subclassShortName", ""),
            sc_src,
            lv,
        )
        scf_lookup[key6] = scf
        key5 = (
            scf["name"],
            scf.get("className", ""),
            scf.get("subclassShortName", ""),
            sc_src,
            lv,
        )
        if key5 not in scf_fallback_lookup or cls_src == "PHB":
            scf_fallback_lookup[key5] = scf

    # Resolve _copy on subclasses
    sc_copy_lookup: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
    for sc in all_raw_subclasses:
        if not isinstance(sc, dict) or not sc.get("name"):
            continue
        sc_copy_lookup[(
            sc["name"],
            sc.get("source", "PHB"),
            sc.get("shortName", sc["name"]),
            sc.get("className", ""),
            sc.get("classSource") or "PHB",
        )] = sc

    def resolve_subclass_copy(sc_obj: dict[str, Any], depth: int = 0) -> dict[str, Any]:
        if "_copy" not in sc_obj or depth > 5:
            return sc_obj
        cp = sc_obj["_copy"]
        base_key = (
            cp.get("name", ""),
            cp.get("source", ""),
            cp.get("shortName", cp.get("name", "")),
            cp.get("className", ""),
            cp.get("classSource") or "PHB",
        )
        base = sc_copy_lookup.get(base_key)
        if not base:
            return sc_obj
        base_res = resolve_subclass_copy(base, depth + 1)
        merged = copy.deepcopy(base_res)
        for k, v in sc_obj.items():
            if k != "_copy":
                merged[k] = v
        return merged

    resolved_subclasses = [
        resolve_subclass_copy(sc)
        for sc in all_raw_subclasses
        if isinstance(sc, dict) and sc.get("name")
    ]

    # Index which (className, subclassName, source) already have an explicit XPHB target
    explicit_xphb_subclasses: set[tuple[str, str, str]] = {
        (sc.get("className", ""), sc["name"], sc.get("source", ""))
        for sc in resolved_subclasses
        if (sc.get("classSource") or "PHB") == "XPHB"
    }

    # Resolve _copy on classes
    cls_lookup = {(x.get("name", ""), x.get("source") or "PHB"): x for x in all_raw_classes if isinstance(x, dict)}

    def find_scf(sf_name: str, sf_cls: str, sf_csrc: str, sf_short: str, sf_ssrc: str, sf_lvl: int) -> dict[str, Any] | None:
        norm_csrc = sf_csrc or "PHB"
        norm_ssrc = sf_ssrc or "PHB"
        found = scf_lookup.get((sf_name, sf_cls, norm_csrc, sf_short, norm_ssrc, sf_lvl))
        if found:
            return found
        return scf_fallback_lookup.get((sf_name, sf_cls, sf_short, norm_ssrc, sf_lvl))

    def resolve_scf_tree(node: Any) -> Any:
        if isinstance(node, list):
            return [resolve_scf_tree(x) for x in node]
        if isinstance(node, dict):
            if node.get("type") == "refSubclassFeature":
                rparts = str(node.get("subclassFeature", "")).split("|")
                if len(rparts) >= 6 and str(rparts[5]).isdigit():
                    sub_obj = find_scf(
                        rparts[0],
                        rparts[1],
                        rparts[2] or "PHB",
                        rparts[3],
                        rparts[4] or "PHB",
                        int(rparts[5]),
                    )
                    if sub_obj:
                        return {
                            "type": "entries",
                            "name": sub_obj.get("name", rparts[0]),
                            "entries": resolve_scf_tree(sub_obj.get("entries", [])),
                        }
            return {k: resolve_scf_tree(v) for k, v in node.items()}
        return node

    def resolve_cf_tree(node: Any, default_cls: str, default_csrc: str) -> Any:
        if isinstance(node, list):
            return [resolve_cf_tree(x, default_cls, default_csrc) for x in node]
        if isinstance(node, dict):
            if node.get("type") == "refClassFeature":
                rparts = str(node.get("classFeature", "")).split("|")
                if len(rparts) >= 4 and str(rparts[3]).isdigit():
                    rn, rc, rcs, rlv = rparts[0], rparts[1] or default_cls, rparts[2] or default_csrc, int(rparts[3])
                    rfs = rparts[4] if len(rparts) >= 5 and rparts[4] else ""
                    cf_sub = (
                        cf_lookup_5.get((rn, rc, rcs, rlv, rfs))
                        if rfs
                        else cf_lookup_4.get((rn, rc, rcs, rlv))
                    )
                    if cf_sub:
                        return {
                            "type": "entries",
                            "name": cf_sub.get("name", rn),
                            "entries": resolve_cf_tree(cf_sub.get("entries", []), rc, rcs),
                        }
            return {k: resolve_cf_tree(v, default_cls, default_csrc) for k, v in node.items()}
        return node

    out: list[dict[str, Any]] = []
    seen_cls_ids: set[str] = set()

    for raw_c in all_raw_classes:
        if not isinstance(raw_c, dict) or not raw_c.get("name"):
            continue
        c = resolve_generic_copy(raw_c, cls_lookup)
        if not c.get("classFeatures"):
            continue
        c_name = c["name"].strip()
        c_src = (c.get("source") or "PHB").strip()
        c_id = make_id(c_name, c_src)
        if c_id in seen_cls_ids:
            continue
        seen_cls_ids.add(c_id)

        division = registry.mark_used(c_src, is_homebrew_origin=(c_src in hb_codes))

        features_by_level: dict[str, list[dict[str, Any]]] = {str(lv): [] for lv in range(1, 21)}
        asi_levels: list[int] = []
        gain_sub_levels: list[int] = []

        for cf_ref in c.get("classFeatures", []):
            gain_sub = False
            if isinstance(cf_ref, dict):
                ref_str = cf_ref.get("classFeature", "")
                gain_sub = bool(cf_ref.get("gainSubclassFeature", False))
            else:
                ref_str = str(cf_ref)
            parts = ref_str.split("|")
            if len(parts) < 4 or not parts[3].isdigit():
                continue
            f_name, f_cls, raw_f_src, f_lvl_str = parts[0], parts[1] or c_name, parts[2] or c_src, parts[3]
            ref_feat_src = parts[4] if len(parts) >= 5 and parts[4] else ""
            f_lvl = int(f_lvl_str)
            if f_lvl < 1 or f_lvl > 20:
                continue
            if gain_sub:
                gain_sub_levels.append(f_lvl)
            if "ability score improvement" in f_name.lower():
                asi_levels.append(f_lvl)

            cf_obj = (
                cf_lookup_5.get((f_name, f_cls, raw_f_src, f_lvl, ref_feat_src))
                if ref_feat_src
                else cf_lookup_4.get((f_name, f_cls, raw_f_src, f_lvl))
            )
            if not cf_obj and raw_f_src != "PHB":
                cf_obj = cf_lookup_4.get((f_name, f_cls, "PHB", f_lvl))

            resolved_src = ref_feat_src or (cf_obj.get("source", raw_f_src) if cf_obj else raw_f_src)
            feat_div = registry.mark_used(resolved_src, is_homebrew_origin=(resolved_src in hb_codes))

            raw_entries = cf_obj.get("entries", []) if cf_obj else []
            resolved_entries = resolve_cf_tree(raw_entries, c_name, c_src)

            features_by_level[str(f_lvl)].append({
                "name": f_name,
                "level": f_lvl,
                "source": resolved_src,
                "division": feat_div,
                "isVariant": bool(cf_obj.get("isClassFeatureVariant", False)) if cf_obj else False,
                "gainSubclassFeature": gain_sub,
                "entries": resolved_entries,
            })

        if not asi_levels:
            asi_levels = [4, 8, 12, 16, 19]
        subclass_level = min(gain_sub_levels) if gain_sub_levels else 3

        # Collect subclasses targeting this exact class, PLUS backwards-compatible PHB homebrew/2014 subclasses for XPHB classes
        subclasses: list[dict[str, Any]] = []
        seen_sc_ids: set[str] = set()

        for sc in resolved_subclasses:
            if sc.get("className") != c_name:
                continue
            sc_target_csrc = sc.get("classSource") or "PHB"
            sc_src = (sc.get("source") or "PHB").strip()
            is_bridged_to_2024 = False

            if sc_target_csrc != c_src:
                # Official D&D 2024 backwards-compatibility bridge: allow PHB subclasses (esp. Homebrew like Tal'Dorei/Humblewood)
                # on XPHB classes if no explicit XPHB version exists
                if c_src == "XPHB" and sc_target_csrc == "PHB" and (c_name, sc["name"], sc_src) not in explicit_xphb_subclasses:
                    is_bridged_to_2024 = True
                else:
                    continue

            if not sc.get("subclassFeatures"):
                continue

            sc_id = make_id(sc["name"], sc_src)
            if sc_id in seen_sc_ids:
                continue
            seen_sc_ids.add(sc_id)

            sc_div = registry.mark_used(sc_src, is_homebrew_origin=(sc_src in hb_codes))

            sc_features: list[dict[str, Any]] = []
            for scf_ref in sc.get("subclassFeatures", []):
                sparts = str(scf_ref).split("|")
                if len(sparts) < 6 or not sparts[5].isdigit():
                    continue
                sf_name, sf_cls, sf_csrc, sf_short, sf_ssrc, sf_lvl_s = (
                    sparts[0],
                    sparts[1] or c_name,
                    sparts[2] or sc_target_csrc,
                    sparts[3] or sc.get("shortName", sc["name"]),
                    sparts[4] or sc_src,
                    sparts[5],
                )
                orig_lvl = int(sf_lvl_s)
                scf_obj = find_scf(sf_name, sf_cls, sf_csrc, sf_short, sf_ssrc, orig_lvl)
                entries = scf_obj.get("entries", []) if scf_obj else []
                resolved_entries = resolve_scf_tree(entries)

                effective_lvl = max(subclass_level, orig_lvl) if is_bridged_to_2024 else orig_lvl
                sc_features.append({
                    "name": sf_name,
                    "level": effective_lvl,
                    "source": sc_src,
                    "division": sc_div,
                    "entries": resolved_entries,
                })

            sub_caster_prog = sc.get("casterProgression")
            sub_pact_slots = PACT_CASTER_SLOTS if sub_caster_prog == "pact" else None
            sub_spell_slots = THIRD_CASTER_SLOTS if sub_caster_prog == "1/3" else None

            subclasses.append({
                "id": sc_id,
                "name": sc["name"],
                "shortName": sc.get("shortName", sc["name"]),
                "source": sc_src,
                "division": sc_div,
                "featProgression": sc.get("featProgression", []),
                "optionalfeatureProgression": sc.get("optionalfeatureProgression", []),
                "casterProgression": sub_caster_prog,
                "spellcastingAbility": sc.get("spellcastingAbility"),
                "cantripProgression": sc.get("cantripProgression"),
                "preparedSpellsProgression": sc.get("preparedSpellsProgression") or sc.get("spellsKnownProgression"),
                "preparedSpellsFormula": sc.get("preparedSpells"),
                "spellSlots": sub_spell_slots,
                "pactSlots": sub_pact_slots,
                "additionalSpells": sc.get("additionalSpells", []),
                "features": sc_features,
            })

        div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
        subclasses.sort(key=lambda s: (0 if s["source"] == c_src else 1, div_rank.get(s["division"], 9), s["name"]))

        sp_data = c.get("startingProficiencies", {})
        skill_choice = {"from": [], "count": 2}
        for sk_item in sp_data.get("skills", []):
            if isinstance(sk_item, dict) and "choose" in sk_item:
                skill_choice = {
                    "from": sk_item["choose"].get("from", []),
                    "count": int(sk_item["choose"].get("count", 2)),
                }

        has_wm_feat = any(
            f.get("name", "").lower() == "weapon mastery"
            for flist in features_by_level.values()
            for f in flist
        )
        mastery_prog = normalize_mastery_progression(
            c.get("itemMasteriesProgression"),
            c_name,
            division=division,
            has_wm_feature=has_wm_feat,
        )

        caster_prog = c.get("casterProgression")
        spell_slots = None
        pact_slots = None
        # Check custom classTableGroups spell slots if present (e.g. Homebrew half-pact or custom casters)
        if caster_prog == "full":
            spell_slots = FULL_CASTER_SLOTS
        elif caster_prog == "artificer":
            spell_slots = HALF_CASTER_SLOTS
        elif caster_prog == "1/2":
            spell_slots = HALF_CASTER_2014_SLOTS if division == "2014" else HALF_CASTER_SLOTS
        elif caster_prog == "1/3":
            spell_slots = THIRD_CASTER_SLOTS
        elif caster_prog == "pact":
            pact_slots = PACT_CASTER_SLOTS

        prim_abilities = []
        for pa in c.get("primaryAbility", []):
            if isinstance(pa, dict):
                for k in pa.keys():
                    if k not in prim_abilities:
                        prim_abilities.append(k)

        prep_prog = c.get("preparedSpellsProgression") or c.get("spellsKnownProgression")
        prep_formula = c.get("preparedSpells")

        out.append({
            "id": c_id,
            "name": c_name,
            "source": c_src,
            "division": division,
            "page": c.get("page"),
            "hd": (c.get("hd") or {}).get("faces", 8) if isinstance(c.get("hd"), dict) else 8,
            "primaryAbilities": prim_abilities,
            "savingThrows": c.get("proficiency", []),
            "armorProficiencies": [
                strip_5e_tags(a.get("proficiency", str(a)) if isinstance(a, dict) else str(a))
                for a in sp_data.get("armor", [])
            ],
            "weaponProficiencies": [
                strip_5e_tags(w.get("proficiency", str(w)) if isinstance(w, dict) else str(w))
                for w in sp_data.get("weapons", [])
            ],
            "toolProficiencies": [strip_5e_tags(str(t)) for t in sp_data.get("tools", [])],
            "skillChoice": skill_choice,
            "startingEquipment": c.get("startingEquipment", {}),
            "subclassTitle": c.get("subclassTitle", "Subclass"),
            "subclassLevel": subclass_level,
            "asiLevels": sorted(list(set(asi_levels))),
            "featProgression": c.get("featProgression", []),
            "optionalfeatureProgression": c.get("optionalfeatureProgression", []),
            "weaponMasteryProgression": mastery_prog,
            "casterProgression": caster_prog,
            "spellcastingAbility": c.get("spellcastingAbility"),
            "cantripProgression": c.get("cantripProgression"),
            "preparedSpellsProgression": prep_prog,
            "preparedSpellsFormula": prep_formula,
            "spellSlots": spell_slots,
            "pactSlots": pact_slots,
            "featuresByLevel": features_by_level,
            "subclasses": subclasses,
        })

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    out.sort(key=lambda x: (0 if x["source"] in ("XPHB", "EFA") else 1, div_rank.get(x["division"], 9), x["name"], x["source"]))
    return out


def parse_items(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    ib = fetch_json("items-base.json", force_refresh)
    it = fetch_json("items.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    hb_baseitems: list[dict[str, Any]] = []
    hb_items: list[dict[str, Any]] = []
    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        hb_baseitems.extend(doc.get("baseitem", []))
        hb_items.extend(doc.get("item", []))

    masteries_map: dict[str, dict[str, Any]] = {}
    for m in ib.get("itemMastery", []):
        if isinstance(m, dict) and m.get("name"):
            m_src = m.get("source", "XPHB")
            if m["name"] not in masteries_map or m_src == "XPHB":
                masteries_map[m["name"]] = {
                    "name": m["name"],
                    "source": m_src,
                    "entries": m.get("entries", []),
                }

    all_base = list(ib.get("baseitem", [])) + list(ddb.get("baseitem", [])) + hb_baseitems
    all_reg = list(it.get("item", [])) + list(ddb.get("item", [])) + hb_items
    item_lookup = {
        (x.get("name", ""), x.get("source", "")): x
        for x in (all_base + all_reg)
        if isinstance(x, dict) and x.get("name")
    }

    def normalize_item(raw_in: dict[str, Any]) -> dict[str, Any]:
        raw = resolve_generic_copy(raw_in, item_lookup)
        i_name = raw["name"].strip()
        i_src = (raw.get("source") or "PHB").strip()
        division = registry.mark_used(i_src, is_homebrew_origin=(i_src in hb_codes))

        raw_type = str(raw.get("type") or "").split("|")[0]
        is_weapon = bool(raw.get("weapon") or raw_type in ("M", "R"))
        is_armor = bool(raw.get("armor") or raw_type in ("LA", "MA", "HA"))
        is_shield = raw_type == "S"

        category = "Gear"
        if is_weapon:
            category = "Weapon"
        elif is_armor:
            category = "Armor"
        elif is_shield:
            category = "Shield"
        elif raw_type in ("AT", "T", "INS", "GS"):
            category = "Tool"
        elif raw_type == "P":
            category = "Potion"
        elif raw_type == "SC":
            category = "Scroll"
        elif raw_type in ("WD", "RD", "ST"):
            category = "Arcane Focus / Rod / Staff / Wand"
        elif raw_type == "RG":
            category = "Ring"
        elif raw.get("wondrous"):
            category = "Wondrous Item"

        props = []
        for p in raw.get("property", []):
            if isinstance(p, dict):
                p_code = str(p.get("uid") or "").split("|")[0]
            else:
                p_code = str(p).split("|")[0]
            if p_code:
                props.append(PROP_NAMES.get(p_code, p_code))

        mastery_names = []
        for m in raw.get("mastery", []):
            if isinstance(m, dict):
                m_name = str(m.get("uid") or m.get("name") or "").split("|")[0].strip()
            else:
                m_name = str(m).split("|")[0].strip()
            if m_name:
                mastery_names.append(m_name)

        armor_type = None
        if raw_type == "LA":
            armor_type = "Light"
        elif raw_type == "MA":
            armor_type = "Medium"
        elif raw_type == "HA":
            armor_type = "Heavy"
        elif raw_type == "S":
            armor_type = "Shield"

        val_cp = raw.get("value", 0) or 0
        val_gp = round(float(val_cp) / 100.0, 2) if isinstance(val_cp, (int, float)) and val_cp else 0

        rarity = str(raw.get("rarity") or "none")
        is_magic = rarity not in ("none", "unknown", "unknown (magic)") or bool(
            raw.get("bonusWeapon") or raw.get("bonusAc") or raw.get("reqAttune") or raw.get("wondrous")
        )

        return {
            "id": make_id(i_name, i_src),
            "name": i_name,
            "source": i_src,
            "division": division,
            "page": raw.get("page"),
            "category": category,
            "rarity": rarity,
            "isMagic": is_magic,
            "reqAttune": raw.get("reqAttune", False),
            "weight": raw.get("weight", 0) or 0,
            "valueGp": val_gp,
            "isWeapon": is_weapon,
            "weaponCategory": raw.get("weaponCategory"),
            "isRanged": raw_type == "R",
            "dmg1": raw.get("dmg1"),
            "dmg2": raw.get("dmg2"),
            "dmgType": DMG_TYPES.get(raw.get("dmgType", ""), raw.get("dmgType", "")),
            "range": raw.get("range"),
            "properties": props,
            "mastery": mastery_names,
            "isArmor": is_armor,
            "isShield": is_shield,
            "armorType": armor_type,
            "ac": raw.get("ac"),
            "strengthReq": int(raw["strength"]) if str(raw.get("strength", "")).isdigit() else None,
            "stealthDisadvantage": bool(raw.get("stealth", False)),
            "bonusWeapon": int(str(raw["bonusWeapon"]).replace("+", "")) if str(raw.get("bonusWeapon", "")).lstrip("+-").isdigit() else 0,
            "bonusAc": int(str(raw["bonusAc"]).replace("+", "")) if str(raw.get("bonusAc", "")).lstrip("+-").isdigit() else 0,
            "bonusSpellAttack": int(str(raw["bonusSpellAttack"]).replace("+", "")) if str(raw.get("bonusSpellAttack", "")).lstrip("+-").isdigit() else 0,
            "bonusSavingThrow": int(str(raw["bonusSavingThrow"]).replace("+", "")) if str(raw.get("bonusSavingThrow", "")).lstrip("+-").isdigit() else 0,
            "entries": raw.get("entries", []),
        }

    seen_ids: set[str] = set()
    items_out: list[dict[str, Any]] = []

    for bi in all_base:
        if not isinstance(bi, dict) or not bi.get("name"):
            continue
        norm = normalize_item(bi)
        if norm["id"] not in seen_ids:
            seen_ids.add(norm["id"])
            items_out.append(norm)

    for ri in all_reg:
        if not isinstance(ri, dict) or not ri.get("name"):
            continue
        norm = normalize_item(ri)
        if norm["id"] not in seen_ids:
            seen_ids.add(norm["id"])
            items_out.append(norm)

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    items_out.sort(key=lambda x: (0 if not x["isMagic"] else 1, div_rank.get(x["division"], 9), x["category"], x["name"]))
    return items_out, masteries_map


def parse_spells(
    registry: SourceRegistry,
    hb_bundles: list[tuple[dict[str, Any], set[str]]],
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    sp_index = fetch_json("spells/index.json", force_refresh)
    sp_sources = fetch_json("spells/sources.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    hb_codes: set[str] = set()
    spell_batches: list[tuple[str, list[dict[str, Any]], bool]] = []

    for src_code, filename in sp_index.items():
        try:
            sp_data = fetch_json(f"spells/{filename}", force_refresh)
            spell_batches.append((src_code, sp_data.get("spell", []), False))
        except Exception as exc:
            print(f"  [Warn] Failed to fetch spell file {filename}: {exc}")

    if ddb.get("spell"):
        spell_batches.append(("DnDBeyondDrops", ddb.get("spell", []), False))

    for doc, codes in hb_bundles:
        hb_codes.update(codes)
        if doc.get("spell"):
            first_code = next(iter(codes), "Homebrew")
            spell_batches.append((first_code, doc.get("spell", []), True))

    all_raw_spells = [sp for _, sp_list, _ in spell_batches for sp in sp_list if isinstance(sp, dict) and sp.get("name")]
    sp_lookup = {(x["name"], x.get("source", "")): x for x in all_raw_spells}

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for batch_src, sp_list, batch_is_hb in spell_batches:
        for raw_sp in sp_list:
            if not isinstance(raw_sp, dict) or not raw_sp.get("name"):
                continue
            sp = resolve_generic_copy(raw_sp, sp_lookup)
            sp_name = sp["name"].strip()
            sp_src = (sp.get("source") or batch_src or "PHB").strip()
            sp_id = make_id(sp_name, sp_src)
            if sp_id in seen_ids:
                continue
            seen_ids.add(sp_id)

            is_hb = batch_is_hb or (sp_src in hb_codes)
            division = registry.mark_used(sp_src, is_homebrew_origin=is_hb)

            src_lookup = sp_sources.get(sp_src, {})
            cls_info = src_lookup.get(sp_name, {})
            classes_list: list[str] = []
            sp_classes_obj = sp.get("classes") if isinstance(sp.get("classes"), dict) else {}
            raw_cls_entries = (
                list(cls_info.get("class", []))
                + list(cls_info.get("classVariant", []))
                + list(sp_classes_obj.get("fromClassList", []))
                + list(sp_classes_obj.get("fromClassListVariant", []))
            )
            for cl in raw_cls_entries:
                if isinstance(cl, dict) and cl.get("name"):
                    cname = cl["name"].strip()
                    if cname not in classes_list:
                        classes_list.append(cname)

            times = sp.get("time", [])
            time_str = "1 Action"
            if times and isinstance(times[0], dict):
                t0 = times[0]
                unit = str(t0.get("unit", "action"))
                num = t0.get("number", 1)
                time_str = f"{num} {unit.title()}" if unit != "bonus" else f"{num} Bonus Action"

            rng = sp.get("range", {}) if isinstance(sp.get("range"), dict) else {}
            dist = rng.get("distance", {}) if isinstance(rng.get("distance"), dict) else {}
            dtype = str(dist.get("type", rng.get("type", "")))
            damount = dist.get("amount", "")
            range_str = f"{damount} {dtype}".strip() if damount else dtype.title()

            comp = sp.get("components", {}) if isinstance(sp.get("components"), dict) else {}
            comp_parts = []
            if comp.get("v"):
                comp_parts.append("V")
            if comp.get("s"):
                comp_parts.append("S")
            if comp.get("m"):
                m_txt = comp["m"].get("text", "") if isinstance(comp["m"], dict) else str(comp["m"])
                comp_parts.append(f"M ({m_txt})" if m_txt else "M")

            durs = sp.get("duration", [])
            dur_str = "Instantaneous"
            concentration = False
            if durs and isinstance(durs[0], dict):
                d0 = durs[0]
                concentration = bool(d0.get("concentration", False))
                if d0.get("type") == "timed":
                    dd = d0.get("duration", {}) if isinstance(d0.get("duration"), dict) else {}
                    dur_str = f"{dd.get('amount', 1)} {dd.get('type', 'minute')}"
                    if concentration:
                        dur_str = f"Concentration, up to {dur_str}"
                elif d0.get("type") == "permanent":
                    dur_str = "Until dispelled"
                else:
                    dur_str = str(d0.get("type", "Instantaneous")).title()

            out.append({
                "id": sp_id,
                "name": sp_name,
                "source": sp_src,
                "division": division,
                "page": sp.get("page"),
                "level": int(sp.get("level", 0) or 0),
                "school": SCHOOL_NAMES.get(sp.get("school", ""), sp.get("school", "")),
                "time": time_str,
                "range": range_str,
                "components": ", ".join(comp_parts),
                "duration": dur_str,
                "concentration": concentration,
                "ritual": bool((sp.get("meta") or {}).get("ritual", False)),
                "classes": classes_list,
                "entries": sp.get("entries", []),
                "entriesHigherLevel": sp.get("entriesHigherLevel", []),
            })

    div_rank = {"2024": 0, "2014": 1, "homebrew": 2}
    out.sort(key=lambda x: (x["level"], div_rank.get(x["division"], 9), x["name"]))
    return out


def build_compendium(force_refresh: bool = False) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    USER_HOMEBREW_DIR.mkdir(parents=True, exist_ok=True)

    registry = SourceRegistry(force_refresh=force_refresh)
    print("Loading 5e.tools Homebrew bundles & custom files...")
    hb_bundles = load_all_homebrew_bundles(registry, force_refresh=force_refresh)
    print(f"  -> {len(hb_bundles)} homebrew bundles loaded")

    print("Syncing Species & Subraces (2024 + 2014 + Homebrew)...")
    species = parse_species(registry, hb_bundles, force_refresh)
    print(f"  -> {len(species)} species")

    print("Syncing Backgrounds (2024 + 2014 + Homebrew)...")
    backgrounds = parse_backgrounds(registry, hb_bundles, force_refresh)
    print(f"  -> {len(backgrounds)} backgrounds")

    print("Syncing Classes & Subclasses (2024 + 2014 + Homebrew)...")
    classes = parse_classes(registry, hb_bundles, force_refresh)
    print(f"  -> {len(classes)} classes ({sum(len(c['subclasses']) for c in classes)} subclasses)")

    print("Syncing Feats (2024 + 2014 + Homebrew)...")
    feats = parse_feats(registry, hb_bundles, force_refresh)
    print(f"  -> {len(feats)} feats")

    print("Syncing Optional Features (2024 + 2014 + Homebrew)...")
    opt_features = parse_optional_features(registry, hb_bundles, force_refresh)
    print(f"  -> {len(opt_features)} optional features")

    print("Syncing Items & Weapon Masteries (2024 + 2014 + Homebrew)...")
    items, masteries = parse_items(registry, hb_bundles, force_refresh)
    print(f"  -> {len(items)} items, {len(masteries)} weapon masteries")

    print("Syncing Spells (2024 + 2014 + Homebrew)...")
    spells = parse_spells(registry, hb_bundles, force_refresh)
    print(f"  -> {len(spells)} spells")

    sources_list = registry.export_sources_list()
    div_counts = {
        div: sum(1 for s in sources_list if s["division"] == div)
        for div in ("2024", "2014", "homebrew")
    }
    print(f"  -> Sources by division: {div_counts}")

    compendium = {
        "meta": {
            "edition": "D&D 5e (2024 + 2014 + Homebrew)",
            "dataOrigin": "https://5e.tools",
            "divisions": div_counts,
            "counts": {
                "species": len(species),
                "backgrounds": len(backgrounds),
                "classes": len(classes),
                "subclasses": sum(len(c["subclasses"]) for c in classes),
                "feats": len(feats),
                "optionalFeatures": len(opt_features),
                "items": len(items),
                "spells": len(spells),
                "sources": len(sources_list),
            },
        },
        "sources": sources_list,
        "species": species,
        "backgrounds": backgrounds,
        "classes": classes,
        "feats": feats,
        "optionalFeatures": opt_features,
        "weaponMasteries": masteries,
        "items": items,
        "spells": spells,
    }

    out_path = DATA_DIR / "compendium_2024.json"
    out_path.write_text(json.dumps(compendium, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"Saved compendium to {out_path} ({size_mb:.2f} MB)")
    return compendium


if __name__ == "__main__":
    build_compendium()
