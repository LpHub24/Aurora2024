"""
Synchronizes D&D 5.5e / 2024 data from 5e.tools official GitHub repository
into a structured local compendium (data/compendium_2024.json).
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import sys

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

# Official 2024+ (5.5e) sources on 5e.tools + D&D Beyond Drops
SOURCES_2024_META: dict[str, dict[str, Any]] = {
    "XPHB": {"name": "Player's Handbook (2024)", "group": "Core 2024", "defaultEnabled": True, "published": "2024-09-17"},
    "XDMG": {"name": "Dungeon Master's Guide (2024)", "group": "Core 2024", "defaultEnabled": True, "published": "2024-11-12"},
    "DnDBeyondDrops": {"name": "D&D Beyond Drops", "group": "D&D Beyond Oficial / Drops", "defaultEnabled": True, "published": "2026-11-05"},
    "FRHoF": {"name": "Forgotten Realms: Heroes of Faerûn", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "FRAiF": {"name": "Forgotten Realms: Adventures in Faerûn", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "EFA": {"name": "Eberron: Forge of the Artificer", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-12-09"},
    "ABH": {"name": "Astarion's Book of Hungers", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "LFL": {"name": "Lorwyn: First Light", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-18"},
    "NF": {"name": "Netheril's Fall", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2025-11-11"},
    "RHW": {"name": "Ravenloft: The Horrors Within", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-06-16"},
    "AU": {"name": "Arcana Unleashed", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-09-15"},
    "HFLotT": {"name": "Heroes' Feast: Legends of the Table", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-09-15"},
    "PL": {"name": "Project Lamordia", "group": "Suplementos 2025+", "defaultEnabled": True, "published": "2026-10-13"},
    "WoW": {"name": "World of Warcraft (Partnered 2024)", "group": "Partnered / Terceros", "defaultEnabled": False, "published": "2026-11-17"},
}

ALLOWED_SOURCES = set(SOURCES_2024_META.keys())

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
    "T": "Thrown",
    "2H": "Two-Handed",
    "V": "Versatile",
}

WEAPON_MASTERY_PROGRESSION_FALLBACK: dict[str, list[int]] = {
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


def normalize_mastery_progression(raw_prog: Any, cls_name: str, has_wm_feature: bool = False) -> list[int]:
    if isinstance(raw_prog, list) and len(raw_prog) == 20 and any(x > 0 for x in raw_prog):
        return [int(x or 0) for x in raw_prog]
    if isinstance(raw_prog, dict) and raw_prog:
        thresholds = sorted((int(k), int(v)) for k, v in raw_prog.items())
        arr = [0] * 20
        cur = 0
        for lv in range(1, 21):
            for tk, tv in thresholds:
                if lv >= tk:
                    cur = tv
            arr[lv - 1] = cur
        return arr
    if cls_name in WEAPON_MASTERY_PROGRESSION_FALLBACK:
        return list(WEAPON_MASTERY_PROGRESSION_FALLBACK[cls_name])
    if has_wm_feature:
        return [2] * 20
    return [0] * 20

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
    req = urllib.request.Request(url, headers={"User-Agent": "Aurora2024-CompendiumSync/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
    cache_file.write_text(raw, encoding="utf-8")
    return json.loads(raw)


def fetch_ddb_drops_json(force_refresh: bool = False) -> dict[str, Any]:
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = RAW_CACHE_DIR / "homebrew__DnDBeyondDrops.json"
    if cache_file.exists() and not force_refresh:
        return json.loads(cache_file.read_text(encoding="utf-8"))
    encoded = urllib.parse.quote(DDB_DROPS_REL_PATH)
    url = HOMEBREW_BASE_URL + encoded
    req = urllib.request.Request(url, headers={"User-Agent": "Aurora2024-CompendiumSync/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
    cache_file.write_text(raw, encoding="utf-8")
    return json.loads(raw)


TAG_RE = re.compile(r"\{@([a-zA-Z0-9_]+)\s+([^{}]+)\}")


def strip_5e_tags(text: str) -> str:
    """Convert 5etools {@tag ...} syntax into clean human-readable text."""
    if not isinstance(text, str):
        return str(text)

    def repl(match: re.Match[str]) -> str:
        tag = match.group(1).lower()
        body = match.group(2)
        parts = body.split("|")
        if tag in ("dc",):
            return f"DC {parts[0]}"
        if tag in ("hit",):
            val = parts[0].strip()
            return f"+{val}" if not val.startswith(("+", "-")) else val
        if tag in ("damage", "dice", "d20", "scaledice", "scaledamage"):
            if tag in ("scaledice", "scaledamage") and len(parts) >= 3:
                return parts[-1]
            return parts[0]
        if tag == "Filter".lower():
            return parts[0]
        if tag == "recharge":
            return f"(Recharge {parts[0]}-6)" if parts[0] else "(Recharge 6)"
        # Standard {@item Name|Source|DisplayText}
        if len(parts) >= 3 and parts[2].strip():
            return parts[2].strip()
        return parts[0].strip()

    prev = None
    cur = text
    while prev != cur:
        prev = cur
        cur = TAG_RE.sub(repl, cur)
    return cur


def make_id(name: str, source: str) -> str:
    return f"{name.strip().lower()}|{source.strip().lower()}"


def is_2024_entry(entry: dict[str, Any]) -> bool:
    src = entry.get("source", "")
    if src not in ALLOWED_SOURCES:
        return False
    if entry.get("_copy") and not entry.get("entries"):
        # still allow if we resolve or keep basic metadata, unless reprinted/superseded
        pass
    return True


def resolve_race_copy(r: dict[str, Any], race_lookup: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    if "_copy" not in r:
        return r
    cp = r["_copy"]
    base = race_lookup.get((cp.get("name", ""), cp.get("source", "")))
    if not base:
        return r
    base_resolved = resolve_race_copy(base, race_lookup)
    merged = dict(base_resolved)
    for k, v in r.items():
        if k not in ("_copy",):
            merged[k] = v
    # Apply simple _mod.entries if present
    mod_entries = cp.get("_mod", {}).get("entries")
    if mod_entries and isinstance(merged.get("entries"), list):
        ents = list(merged["entries"])
        mods = mod_entries if isinstance(mod_entries, list) else [mod_entries]
        for m in mods:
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
                ents = [
                    (items if (isinstance(e, dict) and e.get("name") == target_name) else e)
                    for e in ents
                ]
        merged["entries"] = ents
    return merged


def parse_species(force_refresh: bool = False) -> list[dict[str, Any]]:
    data = fetch_json("races.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)
    all_races = list(data.get("race", [])) + list(ddb.get("race", []))
    race_lookup = {(x.get("name", ""), x.get("source", "")): x for x in all_races}
    out = []
    for raw_r in all_races:
        if not is_2024_entry(raw_r):
            continue
        r = resolve_race_copy(raw_r, race_lookup)
        if r.get("name") == "Variant; Custom Lineage":
            continue
        speed_raw = r.get("speed", 30)
        if isinstance(speed_raw, dict):
            walk_speed = speed_raw.get("walk", 30)
            other_speeds = {k: v for k, v in speed_raw.items() if k != "walk"}
        else:
            walk_speed = speed_raw
            other_speeds = {}

        # Extract lineage / sub-option choices from additionalSpells or entries
        lineages = []
        for sp_block in r.get("additionalSpells", []):
            if sp_block.get("name"):
                lineages.append({
                    "name": sp_block["name"],
                    "ability": sp_block.get("ability"),
                    "known": sp_block.get("known"),
                    "innate": sp_block.get("innate"),
                })

        # Special sub-choices for Dragonborn / Goliath / Human / etc.
        ancestry_options: list[str] = []
        if r["name"] == "Dragonborn" and r["source"] == "XPHB":
            ancestry_options = [
                "Black (Acid)", "Blue (Lightning)", "Brass (Fire)", "Bronze (Lightning)", "Copper (Acid)",
                "Gold (Fire)", "Green (Poison)", "Red (Fire)", "Silver (Cold)", "White (Cold)",
            ]
        elif r["name"] == "Goliath" and r["source"] == "XPHB":
            ancestry_options = [
                "Cloud's Jaunt (Cloud Giant)",
                "Fire's Burn (Fire Giant)",
                "Frost's Chill (Frost Giant)",
                "Hill's Tumble (Hill Giant)",
                "Stone's Endurance (Stone Giant)",
                "Storm's Thunder (Storm Giant)",
            ]

        grants_origin_feat = (r["name"] == "Human" and r["source"] == "XPHB")

        out.append({
            "id": make_id(r["name"], r["source"]),
            "name": r["name"],
            "source": r["source"],
            "page": r.get("page"),
            "creatureTypes": r.get("creatureTypes", ["humanoid"]),
            "sizes": r.get("size", ["M"]),
            "speed": walk_speed,
            "otherSpeeds": other_speeds,
            "darkvision": r.get("darkvision", 0),
            "resist": r.get("resist", []),
            "skillProficiencies": r.get("skillProficiencies", []),
            "toolProficiencies": r.get("toolProficiencies", []),
            "weaponProficiencies": r.get("weaponProficiencies", []),
            "grantsOriginFeat": grants_origin_feat,
            "lineages": lineages,
            "ancestryOptions": ancestry_options,
            "entries": r.get("entries", []),
        })
    out.sort(key=lambda x: (0 if x["source"] == "XPHB" else 1, x["name"]))
    return out


def parse_backgrounds(force_refresh: bool = False) -> list[dict[str, Any]]:
    data = fetch_json("backgrounds.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)
    all_bgs = list(data.get("background", [])) + list(ddb.get("background", []))
    out = []
    for b in all_bgs:
        if not is_2024_entry(b):
            continue
        # Extract allowed abilities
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

        # Extract granted origin feat IDs
        granted_feats: list[str] = []
        for f_obj in b.get("feats", []):
            for fk, fv in f_obj.items():
                if fk.lower() == "anyfromcategory" and isinstance(fv, dict):
                    cats = fv.get("category", ["O"])
                    cat_code = cats[0] if cats else "O"
                    granted_feats.append(f"anyfromcategory:{cat_code.lower()}")
                elif fv:
                    granted_feats.append(fk.lower())

        # Fixed skills
        skills: list[str] = []
        skill_choices: list[dict[str, Any]] = []
        for sp in b.get("skillProficiencies", []):
            for k, v in sp.items():
                if k == "choose" and isinstance(v, dict):
                    skill_choices.append(v)
                elif v is True:
                    skills.append(k)

        # Tools
        tools: list[str] = []
        for tp in b.get("toolProficiencies", []):
            for k, v in tp.items():
                if k == "choose" and isinstance(v, dict):
                    from_list = v.get("from", [])
                    tools.append("Choose: " + ", ".join(from_list))
                elif k == "anyArtisansTool":
                    tools.append(f"Artisan's Tools ({v})")
                elif k == "musicalInstrument":
                    tools.append(f"Musical Instrument ({v})")
                elif k == "gamingSet":
                    tools.append(f"Gaming Set ({v})")
                elif v is True:
                    tools.append(k)

        out.append({
            "id": make_id(b["name"], b["source"]),
            "name": b["name"],
            "source": b["source"],
            "page": b.get("page"),
            "allowedAbilities": allowed_abilities,
            "grantedFeats": granted_feats,
            "skills": skills,
            "skillChoices": skill_choices,
            "tools": tools,
            "startingEquipment": b.get("startingEquipment", []),
            "entries": b.get("entries", []),
        })
    out.sort(key=lambda x: (0 if x["source"] == "XPHB" else 1, x["name"]))
    return out


def parse_feats(force_refresh: bool = False) -> list[dict[str, Any]]:
    data = fetch_json("feats.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)
    all_feats = list(data.get("feat", [])) + list(ddb.get("feat", []))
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
    out = []
    for f in all_feats:
        if not is_2024_entry(f):
            continue
        cat = f.get("category", "G")
        # Extract ability score increase options
        asi_options: list[str] = []
        asi_amount = 0
        asi_fixed: dict[str, int] = {}
        for ab in f.get("ability", []):
            if "choose" in ab:
                ch = ab["choose"]
                asi_options = ch.get("from", [])
                asi_amount = ch.get("amount", 1)
            else:
                for k, v in ab.items():
                    if k in ("str", "dex", "con", "int", "wis", "cha") and isinstance(v, int):
                        asi_fixed[k] = v

        # Level prerequisite
        min_level = 1
        prereq_text_parts = []
        for pr in f.get("prerequisite", []):
            if "level" in pr:
                lvl_val = pr["level"]
                if isinstance(lvl_val, int):
                    min_level = max(min_level, lvl_val)
                    prereq_text_parts.append(f"Level {lvl_val}+")
                elif isinstance(lvl_val, dict) and "level" in lvl_val:
                    min_level = max(min_level, lvl_val["level"])
                    cls_n = lvl_val.get("class", {}).get("name", "")
                    prereq_text_parts.append(f"Level {lvl_val['level']}+ {cls_n}".strip())
            if "ability" in pr:
                ab_reqs = []
                for a_obj in pr["ability"]:
                    for ak, av in a_obj.items():
                        ab_reqs.append(f"{ak.upper()} {av}+")
                if ab_reqs:
                    prereq_text_parts.append(" or ".join(ab_reqs))
            if "spellcasting2020" in pr or "spellcasting" in pr or "spellcastingFeature" in pr:
                prereq_text_parts.append("Spellcasting or Pact Magic")
            if "feat" in pr:
                feat_names = []
                for x in pr["feat"]:
                    if isinstance(x, str):
                        feat_names.append(x.split("|")[0].title())
                if feat_names:
                    prereq_text_parts.append("Feat: " + ", ".join(feat_names))
            if "otherSummary" in pr:
                entry_s = pr["otherSummary"].get("entrySummary") or pr["otherSummary"].get("entry", "")
                if entry_s:
                    prereq_text_parts.append(strip_5e_tags(entry_s))
            if "campaign" in pr:
                prereq_text_parts.append("Campaign: " + ", ".join(pr["campaign"]))
            if "exclusiveFeatCategory" in pr:
                prereq_text_parts.append("Planar Pact (máx. 1)")

        out.append({
            "id": make_id(f["name"], f["source"]),
            "name": f["name"],
            "source": f["source"],
            "page": f.get("page"),
            "category": cat,
            "categoryLabel": cat_labels.get(cat, cat),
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
    out.sort(key=lambda x: (0 if x["source"] == "XPHB" else 1, x["category"], x["name"]))
    return out


def parse_optional_features(force_refresh: bool = False) -> list[dict[str, Any]]:
    data = fetch_json("optionalfeatures.json", force_refresh)
    out = []
    for o in data.get("optionalfeature", []):
        if not is_2024_entry(o):
            continue
        min_level = 1
        prereq_parts = []
        req_opt_ids: list[str] = []
        for pr in o.get("prerequisite", []):
            if "level" in pr:
                lv = pr["level"]
                if isinstance(lv, int):
                    min_level = max(min_level, lv)
                    prereq_parts.append(f"Nivel {lv}+")
                elif isinstance(lv, dict) and "level" in lv:
                    min_level = max(min_level, lv["level"])
                    cn = lv.get("class", {}).get("name", "")
                    prereq_parts.append(f"Nivel {lv['level']}+ {cn}".strip())
            if "pact" in pr:
                prereq_parts.append(f"Pact of the {pr['pact']}")
            if "spell" in pr:
                sp_parts = []
                for s in pr["spell"]:
                    if isinstance(s, str):
                        sp_parts.append(s.split("|")[0].split("#")[0].title())
                    elif isinstance(s, dict):
                        summary = s.get("entrySummary") or s.get("entry") or f"Truco ({s.get('choose', '')})"
                        sp_parts.append(strip_5e_tags(str(summary)))
                if sp_parts:
                    prereq_parts.append("Conjuro: " + ", ".join(sp_parts))
            if "optionalfeature" in pr:
                of_parts = []
                for s in pr["optionalfeature"]:
                    if isinstance(s, str):
                        req_opt_ids.append(s.lower())
                        of_parts.append(s.split("|")[0].title())
                if of_parts:
                    prereq_parts.append("Requiere: " + ", ".join(of_parts))

        is_repeatable = o["name"] in ("Lessons of the First Ones", "Agonizing Blast", "Eldritch Spear", "Repelling Blast") or bool(o.get("repeatable"))
        out.append({
            "id": make_id(o["name"], o["source"]),
            "name": o["name"],
            "source": o["source"],
            "featureTypes": o.get("featureType", []),
            "minLevel": min_level,
            "requiredOptionalFeatures": req_opt_ids,
            "repeatable": is_repeatable,
            "prerequisiteText": "; ".join(prereq_parts),
            "additionalSpells": o.get("additionalSpells", []),
            "entries": o.get("entries", []),
        })
    out.sort(key=lambda x: (x["minLevel"], 0 if x["source"] == "XPHB" else 1, x["name"]))
    return out


def parse_classes(force_refresh: bool = False) -> list[dict[str, Any]]:
    idx = fetch_json("class/index.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)
    ddb_subclasses = ddb.get("subclass", [])
    ddb_sc_features = ddb.get("subclassFeature", [])
    out = []
    for _, filename in idx.items():
        d = fetch_json(f"class/{filename}", force_refresh)
        cf_lookup_5: dict[tuple[str, str, str, int, str], dict[str, Any]] = {}
        cf_lookup_4: dict[tuple[str, str, str, int], dict[str, Any]] = {}
        for cf in d.get("classFeature", []):
            cf_src = cf.get("source", "")
            if cf_src not in ALLOWED_SOURCES:
                continue
            k5 = (cf.get("name", ""), cf.get("className", ""), cf.get("classSource", ""), cf.get("level", 1), cf_src)
            cf_lookup_5[k5] = cf
            k4 = (cf.get("name", ""), cf.get("className", ""), cf.get("classSource", ""), cf.get("level", 1))
            if k4 not in cf_lookup_4 or cf_src == cf.get("classSource"):
                cf_lookup_4[k4] = cf

        scf_lookup: dict[tuple[str, str, str, str, str, int], dict[str, Any]] = {}
        for scf in list(d.get("subclassFeature", [])) + list(ddb_sc_features):
            key = (
                scf.get("name", ""),
                scf.get("className", ""),
                scf.get("classSource", ""),
                scf.get("subclassShortName", ""),
                scf.get("subclassSource", ""),
                scf.get("level", 1),
            )
            scf_lookup[key] = scf

        for c in d.get("class", []):
            if not is_2024_entry(c):
                continue

            # Resolve class features 1..20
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
                if len(parts) < 4:
                    continue
                f_name, f_cls, f_src, f_lvl_str = parts[0], parts[1], parts[2], parts[3]
                ref_feat_src = parts[4] if len(parts) >= 5 and parts[4] else ""
                f_lvl = int(f_lvl_str)
                if gain_sub:
                    gain_sub_levels.append(f_lvl)
                if f_name == "Ability Score Improvement":
                    asi_levels.append(f_lvl)

                cf_obj = (
                    cf_lookup_5.get((f_name, f_cls, f_src, f_lvl, ref_feat_src))
                    if ref_feat_src
                    else cf_lookup_4.get((f_name, f_cls, f_src, f_lvl))
                )
                resolved_src = ref_feat_src or (cf_obj.get("source", f_src) if cf_obj else f_src)
                if resolved_src not in ALLOWED_SOURCES:
                    continue

                features_by_level[str(f_lvl)].append({
                    "name": f_name,
                    "level": f_lvl,
                    "source": resolved_src,
                    "isVariant": bool(cf_obj.get("isClassFeatureVariant", False)) if cf_obj else False,
                    "gainSubclassFeature": gain_sub,
                    "entries": cf_obj.get("entries", []) if cf_obj else [],
                })

            subclass_level = min(gain_sub_levels) if gain_sub_levels else 3

            # Resolve subclasses for this 2024 class
            subclasses = []
            combined_subclasses = list(d.get("subclass", [])) + [
                sc for sc in ddb_subclasses if sc.get("className") == c["name"] and sc.get("classSource") == c["source"]
            ]
            for sc in combined_subclasses:
                if sc.get("className") != c["name"] or sc.get("classSource") != c["source"]:
                    continue
                if sc.get("source") not in ALLOWED_SOURCES:
                    continue
                if not sc.get("subclassFeatures"):
                    continue

                sc_features: list[dict[str, Any]] = []
                for scf_ref in sc.get("subclassFeatures", []):
                    sparts = scf_ref.split("|")
                    if len(sparts) < 6:
                        continue
                    sf_name, sf_cls, sf_csrc, sf_short, sf_ssrc, sf_lvl_s = (
                        sparts[0], sparts[1], sparts[2], sparts[3], sparts[4], sparts[5]
                    )
                    sf_lvl = int(sf_lvl_s)
                    scf_obj = scf_lookup.get((sf_name, sf_cls, sf_csrc, sf_short, sf_ssrc, sf_lvl))
                    entries = scf_obj.get("entries", []) if scf_obj else []
                    # Recursively resolve nested refSubclassFeature inside entries
                    def resolve_scf_tree(node: Any) -> Any:
                        if isinstance(node, list):
                            return [resolve_scf_tree(x) for x in node]
                        if isinstance(node, dict):
                            if node.get("type") == "refSubclassFeature":
                                rparts = node.get("subclassFeature", "").split("|")
                                if len(rparts) >= 6:
                                    sub_obj = scf_lookup.get((
                                        rparts[0], rparts[1], rparts[2], rparts[3], rparts[4], int(rparts[5])
                                    ))
                                    if sub_obj:
                                        return {
                                            "type": "entries",
                                            "name": sub_obj.get("name", rparts[0]),
                                            "entries": resolve_scf_tree(sub_obj.get("entries", [])),
                                        }
                            return {k: resolve_scf_tree(v) for k, v in node.items()}
                        return node

                    resolved_entries = resolve_scf_tree(entries)

                    sc_features.append({
                        "name": sf_name,
                        "level": sf_lvl,
                        "source": sc["source"],
                        "entries": resolved_entries,
                    })

                subclasses.append({
                    "id": make_id(sc["name"], sc["source"]),
                    "name": sc["name"],
                    "shortName": sc.get("shortName", sc["name"]),
                    "source": sc["source"],
                    "featProgression": sc.get("featProgression", []),
                    "optionalfeatureProgression": sc.get("optionalfeatureProgression", []),
                    "casterProgression": sc.get("casterProgression"),
                    "spellcastingAbility": sc.get("spellcastingAbility"),
                    "cantripProgression": sc.get("cantripProgression"),
                    "preparedSpellsProgression": sc.get("preparedSpellsProgression"),
                    "additionalSpells": sc.get("additionalSpells", []),
                    "features": sc_features,
                })

            subclasses.sort(key=lambda s: (0 if s["source"] == "XPHB" else 1, s["name"]))

            # Starting skills
            sp_data = c.get("startingProficiencies", {})
            skill_choice = {"from": [], "count": 2}
            for sk_item in sp_data.get("skills", []):
                if "choose" in sk_item:
                    skill_choice = {
                        "from": sk_item["choose"].get("from", []),
                        "count": sk_item["choose"].get("count", 2),
                    }

            # Mastery progression (normalized to 20-level array)
            has_wm_feat = any(
                f.get("name", "").lower() == "weapon mastery"
                for flist in features_by_level.values()
                for f in flist
            )
            mastery_prog = normalize_mastery_progression(
                c.get("itemMasteriesProgression"), c["name"], has_wm_feature=has_wm_feat
            )

            # Spell slots table
            caster_prog = c.get("casterProgression")
            spell_slots = None
            pact_slots = None
            if caster_prog == "full":
                spell_slots = FULL_CASTER_SLOTS
            elif caster_prog in ("1/2", "artificer"):
                spell_slots = HALF_CASTER_SLOTS
            elif caster_prog == "1/3":
                spell_slots = THIRD_CASTER_SLOTS
            elif caster_prog == "pact":
                pact_slots = PACT_CASTER_SLOTS

            # Primary abilities
            prim_abilities = []
            for pa in c.get("primaryAbility", []):
                for k in pa.keys():
                    if k not in prim_abilities:
                        prim_abilities.append(k)

            out.append({
                "id": make_id(c["name"], c["source"]),
                "name": c["name"],
                "source": c["source"],
                "page": c.get("page"),
                "hd": c.get("hd", {}).get("faces", 8),
                "primaryAbilities": prim_abilities,
                "savingThrows": c.get("proficiency", []),
                "armorProficiencies": [strip_5e_tags(str(a)) for a in sp_data.get("armor", [])],
                "weaponProficiencies": [strip_5e_tags(str(w)) for w in sp_data.get("weapons", [])],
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
                "preparedSpellsProgression": c.get("preparedSpellsProgression"),
                "spellSlots": spell_slots,
                "pactSlots": pact_slots,
                "featuresByLevel": features_by_level,
                "subclasses": subclasses,
            })

    out.sort(key=lambda x: (0 if x["source"] in ("XPHB", "EFA") else 1, x["name"]))
    return out


def parse_items(force_refresh: bool = False) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    ib = fetch_json("items-base.json", force_refresh)
    it = fetch_json("items.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)

    masteries_map: dict[str, dict[str, Any]] = {}
    for m in ib.get("itemMastery", []):
        if m.get("source") in ALLOWED_SOURCES:
            masteries_map[m["name"]] = {
                "name": m["name"],
                "source": m["source"],
                "entries": m.get("entries", []),
            }

    def normalize_item(raw: dict[str, Any], is_base: bool = False) -> dict[str, Any]:
        raw_type = (raw.get("type") or "").split("|")[0]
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
        elif raw_type in ("P",):
            category = "Potion"
        elif raw_type in ("SC",):
            category = "Scroll"
        elif raw_type in ("WD", "RD", "ST"):
            category = "Arcane Focus / Rod / Staff / Wand"
        elif raw_type in ("RG",):
            category = "Ring"
        elif raw.get("wondrous"):
            category = "Wondrous Item"

        props = []
        for p in raw.get("property", []):
            p_code = p.split("|")[0] if isinstance(p, str) else str(p)
            props.append(PROP_NAMES.get(p_code, p_code))

        mastery_names = []
        for m in raw.get("mastery", []):
            if isinstance(m, dict):
                m_name = str(m.get("uid") or m.get("name") or "").split("|")[0].strip()
            else:
                m_name = m.split("|")[0].strip() if isinstance(m, str) else str(m).strip()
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

        # Value in GP
        val_cp = raw.get("value", 0) or 0
        val_gp = round(val_cp / 100.0, 2) if val_cp else 0

        rarity = raw.get("rarity", "none")
        is_magic = rarity not in ("none", "unknown", "unknown (magic)") or bool(
            raw.get("bonusWeapon") or raw.get("bonusAc") or raw.get("reqAttune") or raw.get("wondrous")
        )

        return {
            "id": make_id(raw["name"], raw["source"]),
            "name": raw["name"],
            "source": raw["source"],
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
            "bonusWeapon": int(raw["bonusWeapon"].replace("+", "")) if str(raw.get("bonusWeapon", "")).lstrip("+-").isdigit() else 0,
            "bonusAc": int(raw["bonusAc"].replace("+", "")) if str(raw.get("bonusAc", "")).lstrip("+-").isdigit() else 0,
            "bonusSpellAttack": int(raw["bonusSpellAttack"].replace("+", "")) if str(raw.get("bonusSpellAttack", "")).lstrip("+-").isdigit() else 0,
            "bonusSavingThrow": int(raw["bonusSavingThrow"].replace("+", "")) if str(raw.get("bonusSavingThrow", "")).lstrip("+-").isdigit() else 0,
            "entries": raw.get("entries", []),
        }

    seen_ids: set[str] = set()
    items_out: list[dict[str, Any]] = []

    for bi in list(ib.get("baseitem", [])) + list(ddb.get("baseitem", [])):
        if not is_2024_entry(bi):
            continue
        norm = normalize_item(bi, is_base=True)
        if norm["id"] not in seen_ids:
            seen_ids.add(norm["id"])
            items_out.append(norm)

    for ri in list(it.get("item", [])) + list(ddb.get("item", [])):
        if not is_2024_entry(ri):
            continue
        norm = normalize_item(ri, is_base=False)
        if norm["id"] not in seen_ids:
            seen_ids.add(norm["id"])
            items_out.append(norm)

    items_out.sort(key=lambda x: (0 if not x["isMagic"] else 1, x["category"], x["name"]))
    return items_out, masteries_map


def parse_spells(force_refresh: bool = False) -> list[dict[str, Any]]:
    sp_index = fetch_json("spells/index.json", force_refresh)
    sp_sources = fetch_json("spells/sources.json", force_refresh)
    ddb = fetch_ddb_drops_json(force_refresh)
    out = []

    spell_batches: list[tuple[str, list[dict[str, Any]]]] = []
    for src_code, filename in sp_index.items():
        if src_code not in ALLOWED_SOURCES:
            continue
        sp_data = fetch_json(f"spells/{filename}", force_refresh)
        spell_batches.append((src_code, sp_data.get("spell", [])))
    if ddb.get("spell"):
        spell_batches.append(("DnDBeyondDrops", ddb.get("spell", [])))

    for src_code, sp_list in spell_batches:
        src_lookup = sp_sources.get(src_code, {})

        for sp in sp_list:
            if not is_2024_entry(sp):
                continue
            cls_info = src_lookup.get(sp["name"], {})
            classes_list: list[str] = []
            for cl in list(cls_info.get("class", [])) + list(sp.get("classes", {}).get("fromClassList", [])):
                if cl.get("source") in ALLOWED_SOURCES:
                    if cl["name"] not in classes_list:
                        classes_list.append(cl["name"])

            # Format time
            times = sp.get("time", [])
            time_str = "1 Action"
            if times:
                t0 = times[0]
                unit = t0.get("unit", "action")
                num = t0.get("number", 1)
                time_str = f"{num} {unit.title()}" if unit != "bonus" else f"{num} Bonus Action"

            # Format range
            rng = sp.get("range", {})
            dist = rng.get("distance", {})
            dtype = dist.get("type", "")
            damount = dist.get("amount", "")
            range_str = f"{damount} {dtype}".strip() if damount else dtype.title()

            # Format components
            comp = sp.get("components", {})
            comp_parts = []
            if comp.get("v"):
                comp_parts.append("V")
            if comp.get("s"):
                comp_parts.append("S")
            if comp.get("m"):
                m_txt = comp["m"].get("text", "") if isinstance(comp["m"], dict) else str(comp["m"])
                comp_parts.append(f"M ({m_txt})" if m_txt else "M")

            # Format duration
            durs = sp.get("duration", [])
            dur_str = "Instantaneous"
            concentration = False
            if durs:
                d0 = durs[0]
                concentration = bool(d0.get("concentration", False))
                if d0.get("type") == "timed":
                    dd = d0.get("duration", {})
                    dur_str = f"{dd.get('amount', 1)} {dd.get('type', 'minute')}"
                    if concentration:
                        dur_str = f"Concentration, up to {dur_str}"
                elif d0.get("type") == "permanent":
                    dur_str = "Until dispelled"
                else:
                    dur_str = d0.get("type", "Instantaneous").title()

            out.append({
                "id": make_id(sp["name"], sp["source"]),
                "name": sp["name"],
                "source": sp["source"],
                "page": sp.get("page"),
                "level": sp.get("level", 0),
                "school": SCHOOL_NAMES.get(sp.get("school", ""), sp.get("school", "")),
                "time": time_str,
                "range": range_str,
                "components": ", ".join(comp_parts),
                "duration": dur_str,
                "concentration": concentration,
                "ritual": bool(sp.get("meta", {}).get("ritual", False)),
                "classes": classes_list,
                "entries": sp.get("entries", []),
                "entriesHigherLevel": sp.get("entriesHigherLevel", []),
            })

    out.sort(key=lambda x: (x["level"], x["name"]))
    return out


def build_compendium(force_refresh: bool = False) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("Syncing 2024 Species...")
    species = parse_species(force_refresh)
    print(f"  -> {len(species)} species")

    print("Syncing 2024 Backgrounds...")
    backgrounds = parse_backgrounds(force_refresh)
    print(f"  -> {len(backgrounds)} backgrounds")

    print("Syncing 2024 Classes & Subclasses...")
    classes = parse_classes(force_refresh)
    print(f"  -> {len(classes)} classes ({sum(len(c['subclasses']) for c in classes)} subclasses)")

    print("Syncing 2024 Feats...")
    feats = parse_feats(force_refresh)
    print(f"  -> {len(feats)} feats")

    print("Syncing 2024 Optional Features...")
    opt_features = parse_optional_features(force_refresh)
    print(f"  -> {len(opt_features)} optional features")

    print("Syncing 2024 Items & Weapon Masteries...")
    items, masteries = parse_items(force_refresh)
    print(f"  -> {len(items)} items, {len(masteries)} weapon masteries")

    print("Syncing 2024 Spells...")
    spells = parse_spells(force_refresh)
    print(f"  -> {len(spells)} spells")

    compendium = {
        "meta": {
            "edition": "D&D 5.5e / 2024",
            "dataOrigin": "https://5e.tools",
            "counts": {
                "species": len(species),
                "backgrounds": len(backgrounds),
                "classes": len(classes),
                "subclasses": sum(len(c["subclasses"]) for c in classes),
                "feats": len(feats),
                "optionalFeatures": len(opt_features),
                "items": len(items),
                "spells": len(spells),
            },
        },
        "sources": [
            {"id": code, **meta}
            for code, meta in SOURCES_2024_META.items()
        ],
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
