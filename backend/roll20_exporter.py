"""
Roll20 D&D 2024 Character Sheet Exporter (Beacon Engine: dnd2024byroll20, schema_version 1, sheetVersion 25).
Generates an official Roll20 2024 character JSON identical in structure to native Roll20 D&D 2024 exports,
with strict zero-duplication across attributes, integrants, features, proficiencies, items, and spells.
"""
from __future__ import annotations

import copy
import json
import re
import secrets
import time
from pathlib import Path
from typing import Any

from scripts.sync_5etools import strip_5e_tags

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULTS_PATH = DATA_DIR / "roll20_2024_defaults.json"

R20_ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
R20_NANO = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"

APPLIED_UPDATES_V421 = (
    "upgrade_to_4_2_1,fix_spell_attacks,fix_pc_skill_and_saving_rolls,"
    "fix_pc_saving_rolls,fix_pc_skill_and_saving_rolls_with_expertise,"
    "fix_pc_skill_and_saving_rolls_with_reliable_talent,"
    "enable_powerful_build_on_existing_characters,"
    "fix_pc_global_critical_damage_rolls,fix_pc_global_critical_stacked_damage_rolls,"
    "fix_pc_skill_rolls_tooltips,fix_pc_global_statical_critical_damage,"
    "fix_spell_school_ouput,fix_pc_global_multiple_statical_critical_damage,"
    "fix_spell_savedc_output,fix_spellpoints,fix_advantage_query,"
    "fix_attacks_spelllink,fix_pc_skills_when_jack_and_odd_prof,"
    "fix_armor_stealth_penalty,fix_pc_printedskills"
)

ABILITY_MAP = [
    ("str", "strength", "Strength"),
    ("dex", "dexterity", "Dexterity"),
    ("con", "constitution", "Constitution"),
    ("int", "intelligence", "Intelligence"),
    ("wis", "wisdom", "Wisdom"),
    ("cha", "charisma", "Charisma"),
]

SKILL_MAP = [
    ("athletics", "athletics", "Athletics", "Strength"),
    ("acrobatics", "acrobatics", "Acrobatics", "Dexterity"),
    ("sleight of hand", "sleight_of_hand", "Sleight of Hand", "Dexterity"),
    ("stealth", "stealth", "Stealth", "Dexterity"),
    ("arcana", "arcana", "Arcana", "Intelligence"),
    ("history", "history", "History", "Intelligence"),
    ("investigation", "investigation", "Investigation", "Intelligence"),
    ("nature", "nature", "Nature", "Intelligence"),
    ("religion", "religion", "Religion", "Intelligence"),
    ("animal handling", "animal_handling", "Animal Handling", "Wisdom"),
    ("insight", "insight", "Insight", "Wisdom"),
    ("medicine", "medicine", "Medicine", "Wisdom"),
    ("perception", "perception", "Perception", "Wisdom"),
    ("survival", "survival", "Survival", "Wisdom"),
    ("deception", "deception", "Deception", "Charisma"),
    ("intimidation", "intimidation", "Intimidation", "Charisma"),
    ("performance", "performance", "Performance", "Charisma"),
    ("persuasion", "persuasion", "Persuasion", "Charisma"),
]

LEVEL_WORDS = {
    0: "CANTRIP",
    1: "FIRST",
    2: "SECOND",
    3: "THIRD",
    4: "FOURTH",
    5: "FIFTH",
    6: "SIXTH",
    7: "SEVENTH",
    8: "EIGHTH",
    9: "NINTH",
}

WM_APPLIES_MAP = {
    "Cleave": "On Hit",
    "Graze": "On Miss",
    "Nick": "On Attack",
    "Push": "On Hit",
    "Sap": "On Hit",
    "Slow": "On Hit",
    "Topple": "On Hit",
    "Vex": "On Hit",
}

KINGDOM_ACTIONS = [
    ("kingdom_culture_action", "kingdom-culture-action"),
    ("kingdom_economy_action", "kingdom-economy-action"),
    ("kingdom_loyalty_action", "kingdom-loyalty-action"),
    ("kingdom_stability_action", "kingdom-stability-action"),
    ("kingdom_agriculture_action", "kingdom-agriculture-action"),
    ("kingdom_arts_action", "kingdom-arts-action"),
    ("kingdom_boating_action", "kingdom-boating-action"),
    ("kingdom_defense_action", "kingdom-defense-action"),
    ("kingdom_engineering_action", "kingdom-engineering-action"),
    ("kingdom_exploration_action", "kingdom-exploration-action"),
    ("kingdom_folklore_action", "kingdom-folklore-action"),
    ("kingdom_industry_action", "kingdom-industry-action"),
    ("kingdom_intrigue_action", "kingdom-intrigue-action"),
    ("kingdom_magic_action", "kingdom-magic-action"),
    ("kingdom_politics_action", "kingdom-politics-action"),
    ("kingdom_scholarship_action", "kingdom-scholarship-action"),
    ("kingdom_statecraft_action", "kingdom-statecraft-action"),
    ("kingdom_trade_action", "kingdom-trade-action"),
    ("kingdom_warfare_action", "kingdom-warfare-action"),
    ("kingdom_wilderness_action", "kingdom-wilderness-action"),
    ("army_scouting_action", "army-scouting-action"),
    ("army_maneuver_action", "army-maneuver-action"),
    ("army_morale_action", "army-morale-action"),
    ("army_ranged_action", "army-ranged-action"),
]

_DEFAULTS_CACHE: dict[str, Any] | None = None


def _load_defaults() -> dict[str, Any]:
    global _DEFAULTS_CACHE
    if _DEFAULTS_CACHE is None:
        _DEFAULTS_CACHE = json.loads(DEFAULTS_PATH.read_text(encoding="utf-8"))
    return _DEFAULTS_CACHE


def jdump(val: Any) -> str:
    """Compact JSON stringification matching Roll20 Beacon's nested array encoding."""
    return json.dumps(val, ensure_ascii=False, separators=(",", ":"))


def entries_to_plain_paragraphs(entries: Any) -> str:
    """Convert nested 5e.tools entries into clean multi-paragraph plain text for Roll20."""
    lines: list[str] = []

    def walk(node: Any) -> None:
        if not node:
            return
        if isinstance(node, str):
            lines.append(strip_5e_tags(node))
        elif isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            ntype = node.get("type", "entries")
            name = strip_5e_tags(str(node["name"])).strip() if node.get("name") else ""
            if ntype in ("item", "itemSub"):
                if "entry" in node:
                    body = strip_5e_tags(str(node["entry"]))
                    lines.append(f"{name}. {body}".strip(". ") if name else body)
                elif "entries" in node:
                    sub_parts = [strip_5e_tags(str(e)) for e in node["entries"] if isinstance(e, str)]
                    joined = " ".join(sub_parts)
                    lines.append(f"{name}. {joined}".strip() if name else joined)
                return
            if ntype == "list":
                for it in node.get("items", []):
                    if isinstance(it, str):
                        lines.append(f"• {strip_5e_tags(it)}")
                    else:
                        walk(it)
                return
            if name and "entries" in node and node["entries"] and isinstance(node["entries"][0], str):
                first = strip_5e_tags(node["entries"][0])
                lines.append(f"{name}. {first}")
                for rest in node["entries"][1:]:
                    walk(rest)
                return
            if name:
                lines.append(name)
            if "entries" in node:
                walk(node["entries"])

    walk(entries)
    return "\n\n".join(line for line in lines if line.strip())


def parse_dice_expr(dice_str: str) -> tuple[int, str, int]:
    """Parse '2d6+1' or '1d8' into (dice_count, 'd6', flat_bonus)."""
    s = (dice_str or "").strip().replace(" ", "")
    m = re.match(r"^(\d+)d(\d+)([+-]\d+)?$", s, re.I)
    if not m:
        return 1, "d4", 0
    cnt = int(m.group(1))
    faces = f"d{int(m.group(2))}"
    bonus = int(m.group(3)) if m.group(3) else 0
    return cnt, faces, bonus


def extract_spell_damage_and_save(plain_desc: str) -> tuple[str, str, str, str]:
    """
    Inspect spell plain text to detect Ranged/Melee Spell Attack or Saving Throw
    and primary damage dice + damage type for Roll20 2024 Spell/Attack/Damage integrants.
    """
    low = plain_desc.lower()
    attack_kind = ""
    if "melee spell attack" in low:
        attack_kind = "Melee"
    elif "ranged spell attack" in low:
        attack_kind = "Ranged"

    save_ability = ""
    save_match = re.search(
        r"(strength|dexterity|constitution|intelligence|wisdom|charisma)\s+saving\s+throw",
        plain_desc,
        re.I,
    )
    if save_match:
        save_ability = save_match.group(1).capitalize()

    dmg_dice = ""
    dmg_type = ""
    dmg_match = re.search(
        r"\b(\d+d\d+(?:\s*\+\s*\d+)?)\s+(Acid|Bludgeoning|Cold|Fire|Force|Lightning|Necrotic|Piercing|Poison|Psychic|Radiant|Slashing|Thunder)\s+damage",
        plain_desc,
        re.I,
    )
    if dmg_match:
        dmg_dice = dmg_match.group(1).replace(" ", "")
        dmg_type = dmg_match.group(2).capitalize()
    else:
        multi_dmg_match = re.search(
            r"\btakes?\s+(\d+d\d+(?:\s*\+\s*\d+)?)\s+damage(?:\s+of\s+a\s+type\s+you\s+choose:\s*(Acid|Bludgeoning|Cold|Fire|Force|Lightning|Necrotic|Piercing|Poison|Psychic|Radiant|Slashing|Thunder))?",
            plain_desc,
            re.I,
        )
        if multi_dmg_match:
            dmg_dice = multi_dmg_match.group(1).replace(" ", "")
            dmg_type = (multi_dmg_match.group(2) or "Force").capitalize()

    return attack_kind, save_ability, dmg_dice, dmg_type


def normalize_casting_time(raw_time: str) -> str:
    low = (raw_time or "1 Action").strip().lower()
    if "bonus" in low:
        return "Bonus Action"
    if "reaction" in low:
        return "Reaction"
    if "action" in low and not any(u in low for u in ("minute", "hour")):
        return "Action"
    return (raw_time or "Action").strip()


def _dedup_ci(seq: list[Any]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for x in seq:
        s = str(x or "").strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def generate_roll20_json(payload: dict[str, Any], compendium: dict[str, Any]) -> dict[str, Any]:
    defaults = _load_defaults()
    char = payload.get("character") or {}
    sh = payload.get("computed") or {}
    now_ms = int(time.time() * 1000)

    used_r20_ids: set[str] = set()
    used_int_ids: set[str] = set()
    used_short_ids: set[str] = set()

    def gen_r20_push_id(prefix: str = "-P0") -> str:
        rem = 20 - len(prefix)
        while True:
            cid = prefix + "".join(secrets.choice(R20_ALNUM) for _ in range(rem))
            if cid not in used_r20_ids:
                used_r20_ids.add(cid)
                return cid

    def gen_int_id(length: int = 21) -> str:
        while True:
            cid = "".join(secrets.choice(R20_NANO) for _ in range(length))
            if not cid.startswith("-") and cid not in used_int_ids:
                used_int_ids.add(cid)
                return cid

    def gen_short_id(length: int = 9) -> str:
        while True:
            sid = "".join(secrets.choice(R20_NANO) for _ in range(length))
            if not sid.startswith("-") and sid not in used_short_ids:
                used_short_ids.add(sid)
                return sid

    char_id = gen_r20_push_id("-P4")
    iter_id = gen_int_id(21)
    update_id = gen_int_id(21)

    char_name = (char.get("name") or "Nuevo Aventurero").strip()
    lvl = max(1, min(20, int(sh.get("level") or char.get("level") or 1)))
    pb = int(sh.get("profBonus") or (2 + (lvl - 1) // 4))
    hd = int(sh.get("hd") or 8)
    max_hp = int(sh.get("maxHp") or 10)
    ac_val = int(sh.get("ac") or 10)
    speed_val = int(sh.get("speed") or 30)
    init_val = int(sh.get("initiative") or 0)
    xp_val = int(char.get("xp") or 0)

    species_obj = sh.get("species") or {}
    cls_obj = sh.get("cls") or {}
    sub_obj = sh.get("subclass") or {}
    bg_obj = sh.get("background") or {}

    cls_name = cls_obj.get("name") or "Fighter"
    sub_name = sub_obj.get("name") or ""
    species_name = species_obj.get("name") or "Human"
    lineage_str = char.get("speciesLineage") or char.get("speciesAncestry") or ""
    species_display = f"{species_name} ({lineage_str})" if lineage_str else species_name

    size_code = char.get("speciesSize") or "M"
    size_full = "Small" if size_code == "S" else "Medium"
    creature_types = species_obj.get("creatureTypes") or ["Humanoid"]
    creature_type_str = str(creature_types[0]).capitalize()

    coins = char.get("coins") or {}
    pp_val = int(coins.get("pp") or 0)
    gp_val = int(coins.get("gp") or 0)
    ep_val = int(coins.get("ep") or 0)
    sp_val = int(coins.get("sp") or 0)
    cp_val = int(coins.get("cp") or 0)

    # --- 1. Clone Default System Integrants (71 core Beacon engine integrants) ---
    integrants: dict[str, dict[str, Any]] = copy.deepcopy(defaults["systemIntegrants"])
    for sys_k, sys_v in integrants.items():
        used_int_ids.add(sys_k)
        if sys_v.get("shortID"):
            used_short_ids.add(str(sys_v["shortID"]))

    def put_integrant(obj: dict[str, Any], explicit_id: str | None = None) -> str:
        iid = explicit_id or obj.get("_id") or gen_int_id()
        used_int_ids.add(iid)
        sid = obj.get("shortID") or gen_short_id()
        used_short_ids.add(sid)
        base = {
            "_enabled": True,
            "_id": iid,
            "builderDisplayName": "",
            "childIDs": "[]",
            "createdTime": now_ms,
            "label": "",
            "name": "",
            "parentID": "",
            "shortID": sid,
            "source": "",
        }
        base.update(obj)
        base["_id"] = iid
        base["shortID"] = sid
        integrants[iid] = base
        return iid

    def append_child(parent_id: str, child_id: str) -> None:
        p_obj = integrants.get(parent_id)
        if not p_obj:
            return
        cur = json.loads(p_obj.get("childIDs") or "[]")
        if child_id not in cur:
            cur.append(child_id)
            p_obj["childIDs"] = jdump(cur)

    # Update system Currency integrants directly (zero duplicate currency integrants)
    currency_values = {
        "platinum": pp_val,
        "gold": gp_val,
        "electrum": ep_val,
        "silver": sp_val,
        "copper": cp_val,
    }
    for cur_key, cur_amt in currency_values.items():
        if cur_key in integrants:
            integrants[cur_key]["value"] = cur_amt

    # Update system Darkvision Sense integrant directly (zero duplicate Sense integrants)
    darkvision_ft = int(species_obj.get("darkvision") or 0)
    if "01b4bc8e-5fe9-4f37-9a4d-206868327275" in integrants:
        integrants["01b4bc8e-5fe9-4f37-9a4d-206868327275"]["valueFormula"] = {"flatValue": darkvision_ft}

    # --- 2. Species, Speed & Class / Class Level Integrants ---
    put_integrant({
        "builderIteration": iter_id,
        "description": entries_to_plain_paragraphs(species_obj.get("entries") or []),
        "name": species_display,
        "preventSubspecies": False,
        "source": "Custom",
        "type": "Species",
    })

    species_traits_order: list[str] = []
    feats_order: list[str] = []
    class_features_order: list[str] = []
    other_features_order: list[str] = []
    effect_order: list[str] = []
    resource_order: list[str] = []
    equipment_order: list[str] = []
    possessions_order: list[str] = []
    attack_order: list[str] = ["unarmed-strike"]
    weapon_mastery_order: list[str] = []

    # Species Speed Feature + Walk Speed child integrant
    speed_feat_id = put_integrant({
        "customSourceText": "",
        "description": f"{speed_val} feet",
        "name": "Speed",
        "source": "Species",
        "type": "Features",
    })
    species_traits_order.append(speed_feat_id)
    walk_speed_id = put_integrant({
        "calculation": "Set Base",
        "label": "Walk Speed",
        "name": "Walk Speed",
        "parentID": speed_feat_id,
        "speed": "Walk",
        "type": "Speed",
        "valueFormula": {
            "ability": {"ability": "Strength", "add": False},
            "classLevel": {"add": False, "className": cls_name},
            "flatValue": speed_val,
            "level": {"add": False},
            "proficiency": {"add": False},
            "round": "Down",
        },
    })
    append_child(speed_feat_id, walk_speed_id)

    # Class & Subclass Integrants
    class_id = gen_int_id(24)
    put_integrant({
        "builderIteration": iter_id,
        "compendiumPageID": class_id,
        "name": cls_name,
        "recordName": cls_name,
        "source": "Custom",
        "type": "Class",
    }, explicit_id=class_id)

    subclass_id = ""
    if sub_name:
        subclass_id = put_integrant({
            "builderIteration": iter_id,
            "classID": class_id,
            "name": sub_name,
            "parentID": class_id,
            "recordName": sub_name,
            "source": "Class",
            "sourceID": class_id,
            "type": "Subclass",
        })
        append_child(class_id, subclass_id)

    # Class Level 1..lvl Integrants + Hit Dice & Hit Points
    breakdown = sh.get("breakdown") or {}
    con_mod = int((breakdown.get("con") or {}).get("mod") or 0)
    avg_hp_step = (hd // 2) + 1
    class_level_ids: list[str] = []

    for lv in range(1, lvl + 1):
        cl_id = put_integrant({
            "builderIteration": iter_id,
            "classID": class_id,
            "level": lv,
            "name": cls_name,
            "parentID": class_id,
            "recordName": f"{cls_name} Level {lv}",
            "source": "Class",
            "sourceID": class_id,
            "subClassID": subclass_id if lv >= 3 else "",
            "totalLevel": 1,
            "type": "Class Level",
        })
        class_level_ids.append(cl_id)
        append_child(class_id, cl_id)

        hd_id = put_integrant({
            "ability": "Constitution",
            "builderIteration": iter_id,
            "classID": class_id,
            "compendiumPageID": class_id,
            "dieCount": 1,
            "dieSize": hd,
            "name": f"{cls_name} Hit Dice (Level {lv})",
            "parentID": cl_id,
            "recordName": f"{cls_name} Hit Dice (Level {lv})",
            "recovery": "Long",
            "source": "Class",
            "sourceID": class_id,
            "type": "Hit Dice",
        })
        append_child(cl_id, hd_id)

        hp_flat = hd if lv == 1 else avg_hp_step
        hp_lbl = f"Hit Points - Fixed - Level 1" if lv == 1 else f"Hit Points - Average - Level {lv}"
        hp_id = put_integrant({
            "builderIteration": iter_id,
            "calculation": "Modify",
            "compendiumPageID": "",
            "hitpointType": "Maximum",
            "isFixed": lv == 1,
            "isTemp": False,
            "label": hp_lbl,
            "name": hp_lbl,
            "parentID": cl_id,
            "source": "Class",
            "sourceID": class_id,
            "type": "Hit Points",
            "valueFormula": {
                "ability": {"add": True, "name": "Constitution"},
                "flatValue": hp_flat,
            },
        })
        append_child(cl_id, hp_id)

    lvl1_id = class_level_ids[0]

    # Exact Max HP alignment (handles Tough, Dwarf Toughness, Draconic Resilience, or Manual HP)
    expected_hp = max(1, (hd + con_mod) + (lvl - 1) * (avg_hp_step + con_mod))
    hp_delta = max_hp - expected_hp
    if hp_delta != 0:
        hp_mod_id = put_integrant({
            "calculation": "Modify",
            "compendiumPageID": "",
            "hitpointType": "Maximum",
            "isFixed": False,
            "isTemp": False,
            "label": "Bonus Hit Points",
            "name": "Bonus Hit Points",
            "parentID": lvl1_id,
            "source": "Custom",
            "type": "Hit Points",
            "valueFormula": {"flatValue": hp_delta},
        })
        append_child(lvl1_id, hp_mod_id)

    # --- 3. Ability Score Integrants (Base + Background/Feat/ASI Modifiers) ---
    for short_k, _, cap_name in ABILITY_MAP:
        bd = breakdown.get(short_k) or {"base": 10, "total": 10, "mod": 0}
        base_score = int(bd.get("base") if bd.get("base") is not None else bd.get("total", 10))
        total_score = int(bd.get("total", base_score))
        ab_set_id = put_integrant({
            "ability": cap_name,
            "builderIteration": iter_id,
            "calculation": "Set Base",
            "label": "Ability Score Custom",
            "name": f"Ability Score Custom - {short_k.upper()}",
            "parentID": lvl1_id,
            "source": "Class",
            "sourceID": class_id,
            "type": "Ability Score",
            "valueFormula": {"flatValue": base_score},
        })
        append_child(lvl1_id, ab_set_id)

        ab_diff = total_score - base_score
        if ab_diff != 0:
            put_integrant({
                "ability": cap_name,
                "calculation": "Modify",
                "source": "Custom",
                "type": "Ability Score",
                "valueFormula": {"flatValue": ab_diff},
            })

    # Initiative extra modifier if different from DEX mod (e.g. Alert feat, Jack of All Trades, Subclass)
    dex_mod = int((breakdown.get("dex") or {}).get("mod") or 0)
    init_extra = init_val - dex_mod
    if init_extra != 0:
        put_integrant({
            "bonusCategory": jdump(["Initiative"]),
            "bonusDetails": "Modifier",
            "bonusValue": init_extra,
            "diceCount": 1,
            "label": "Initiative Bonus",
            "name": "Initiative Bonus",
            "source": "Custom",
            "totalRoll": False,
            "type": "Roll Bonus",
        })

    # --- 4. Proficiencies & Languages (Strictly Deduplicated) ---
    saves = sh.get("savingThrows") or {}
    seen_profs: set[tuple[str, str]] = set()

    def add_proficiency(
        category: str,
        prof_name: str,
        prof_level: str = "Proficient",
        source_str: str = "Class",
        roll_ab: str = "Query Attribute",
        attach_lvl1: bool = False,
    ) -> None:
        clean_p = prof_name.strip()
        if not clean_p:
            return
        pk = (category.lower(), clean_p.lower())
        if pk in seen_profs:
            return
        seen_profs.add(pk)
        pid = put_integrant({
            "builderIteration": iter_id if attach_lvl1 else "",
            "category": category,
            "compendiumPageID": class_id if attach_lvl1 else "",
            "increaseIfAlreadyAt": False,
            "name": f"{cls_name} {clean_p} {category} Proficiency" if attach_lvl1 else "Custom",
            "notes": "",
            "parentID": lvl1_id if attach_lvl1 else "",
            "proficiency": clean_p,
            "proficiencyLevel": prof_level,
            "rollAbility": roll_ab,
            "source": source_str,
            "sourceID": class_id if attach_lvl1 else "",
            "type": "Proficiency",
        })
        if attach_lvl1:
            append_child(lvl1_id, pid)

    for short_k, _, cap_name in ABILITY_MAP:
        sv = saves.get(short_k) or {}
        if sv.get("proficient"):
            add_proficiency("Saving Throw", cap_name, "Proficient", "Class", "Query Attribute", attach_lvl1=True)

    skills_computed = sh.get("skills") or {}
    for sk_key, _, sk_title, _ in SKILL_MAP:
        sk_data = skills_computed.get(sk_key) or {}
        if sk_data.get("expertise"):
            add_proficiency("Skill", sk_title, "Expert", "Class", "Query Attribute", attach_lvl1=True)
        elif sk_data.get("proficient"):
            add_proficiency("Skill", sk_title, "Proficient", "Class", "Query Attribute", attach_lvl1=True)

    armor_norm_map = {
        "light": "Light",
        "light armor": "Light",
        "medium": "Medium",
        "medium armor": "Medium",
        "heavy": "Heavy",
        "heavy armor": "Heavy",
        "shield": "Shields",
        "shields": "Shields",
    }
    for raw_arm in _dedup_ci(cls_obj.get("armorProficiencies") or []):
        mapped_arm = armor_norm_map.get(raw_arm.lower(), raw_arm.capitalize())
        add_proficiency("Armor", mapped_arm, "Proficient", "Class", "Query Attribute", attach_lvl1=True)

    weapon_norm_map = {
        "simple": "Simple",
        "simple weapons": "Simple",
        "martial": "Martial",
        "martial weapons": "Martial",
    }
    for raw_wp in _dedup_ci(cls_obj.get("weaponProficiencies") or []):
        mapped_wp = weapon_norm_map.get(raw_wp.lower(), raw_wp)
        add_proficiency("Weapon", mapped_wp, "Proficient", "Class", "Query Attribute", attach_lvl1=True)

    for tl in _dedup_ci(sh.get("grantedTools") or []):
        add_proficiency("Tool", tl, "Proficient", "Custom", "Dexterity", attach_lvl1=False)

    for lang in _dedup_ci(char.get("languages") or ["Common"]) or ["Common"]:
        put_integrant({
            "name": lang,
            "source": "Custom",
            "type": "Language",
        })

    # --- 5. Features: Species Traits, Background, Feats, Invocations & Class Features (Zero Duplicates) ---
    seen_features_by_cat: dict[str, dict[str, str]] = {
        "Species": {},
        "Feat": {},
        "Class": {},
        "Background": {},
    }

    def add_feature_integrant(
        name: str,
        desc: str,
        source_cat: str,
        order_list: list[str],
        parent_level: int = 0,
    ) -> str:
        clean_n = name.strip()
        if not clean_n:
            return ""
        clean_d = desc.strip() or clean_n
        cat_map = seen_features_by_cat.setdefault(source_cat, {})
        norm_k = clean_n.lower()

        if norm_k in cat_map:
            ex_id = cat_map[norm_k]
            prev_d = integrants[ex_id].get("description") or ""
            if clean_d == prev_d or clean_d in prev_d:
                return ex_id
            if prev_d in clean_d:
                integrants[ex_id]["description"] = clean_d
                return ex_id
            integrants[ex_id]["description"] = f"{prev_d}\n\n{clean_d}"
            return ex_id

        parent_cl = class_level_ids[parent_level - 1] if (source_cat == "Class" and 1 <= parent_level <= len(class_level_ids)) else ""
        fid = put_integrant({
            "builderIteration": iter_id if parent_cl else "",
            "compendiumPageID": class_id if parent_cl else "",
            "customSourceText": "",
            "description": clean_d,
            "name": clean_n,
            "parentID": parent_cl,
            "source": source_cat,
            "sourceID": class_id if parent_cl else "",
            "type": "Features",
        })
        if parent_cl:
            append_child(parent_cl, fid)
        cat_map[norm_k] = fid
        order_list.append(fid)
        return fid

    # Species Traits (avoid duplicate Darkvision if already present in species entries)
    species_entries = species_obj.get("entries") or []
    has_explicit_darkvision_entry = any(
        isinstance(ent, dict) and "darkvision" in str(ent.get("name") or "").lower()
        for ent in species_entries
    )
    if darkvision_ft > 0 and not has_explicit_darkvision_entry:
        add_feature_integrant(
            "Darkvision",
            f"You have Darkvision with a range of {darkvision_ft} feet.",
            "Species",
            species_traits_order,
        )
    for ent in species_entries:
        if isinstance(ent, dict) and ent.get("name"):
            if str(ent["name"]).strip().lower() == "speed":
                continue
            add_feature_integrant(
                str(ent["name"]),
                entries_to_plain_paragraphs(ent.get("entries") or []),
                "Species",
                species_traits_order,
            )

    # Background Feature
    if bg_obj.get("name"):
        add_feature_integrant(
            f"Background: {bg_obj['name']}",
            entries_to_plain_paragraphs(bg_obj.get("entries") or []),
            "Background",
            other_features_order,
        )

    # Active Feats & Fighting Styles
    for af in sh.get("activeFeats") or []:
        f_obj = af.get("feat") or {}
        if f_obj.get("name"):
            add_feature_integrant(
                str(f_obj["name"]),
                entries_to_plain_paragraphs(f_obj.get("entries") or []),
                "Feat",
                feats_order,
            )

    # Active Class Orders (Divine Order / Primal Order / Blessed Strikes / Elemental Fury)
    chosen_orders = char.get("classSpecialChoices") or {}
    for ord_def in (sh.get("specialMeta") or {}).get("orders") or []:
        val = chosen_orders.get(ord_def.get("key"))
        if val:
            opt_m = next((x for x in ord_def.get("options", []) if x.get("id") == val), None)
            if opt_m:
                add_feature_integrant(
                    f"{ord_def.get('title', '')}: {opt_m['name']}",
                    opt_m.get("desc", ""),
                    "Class",
                    class_features_order,
                    parent_level=int(ord_def.get("minLevel") or 1),
                )

    # Active Optional Features (Warlock Invocations, Metamagic, Battle Master Maneuvers, Arcane Shots)
    for ao in sh.get("activeOptionalFeatures") or []:
        opt_obj = ao.get("opt") or {}
        if opt_obj.get("name"):
            add_feature_integrant(
                str(opt_obj["name"]),
                entries_to_plain_paragraphs(opt_obj.get("entries") or []),
                "Class",
                class_features_order,
                parent_level=1,
            )

    # Class & Subclass Features (Lv 1..lvl, skipping empty placeholders, enriching Weapon Mastery)
    masteries_lookup = compendium.get("weaponMasteries") or {}
    skip_r20_placeholders = {
        "ability score improvement",
        "epic boon",
        "subclass feature",
        "eldritch invocation options",
        "metamagic options",
        "maneuver options",
        "arcane shot options",
        f"{cls_name.lower()} subclass",
    }
    spellcasting_parent_feat_id = ""

    for cf in sh.get("unlockedFeatures") or []:
        cf_name = str(cf.get("name") or "").strip()
        if not cf_name or cf_name.lower() in skip_r20_placeholders:
            continue
        cf_desc = entries_to_plain_paragraphs(cf.get("entries") or [])
        if cf_name.lower() == "weapon mastery" and (sh.get("activeMasteries") or []):
            w_by_name = {
                str(it.get("name", "")).lower(): it
                for it in (compendium.get("items") or [])
                if it.get("isWeapon") and it.get("mastery")
            }
            chosen_lines = []
            for wm_n in dict.fromkeys(sh.get("activeMasteries") or []):
                w_it = w_by_name.get(str(wm_n).lower())
                p_nm = (w_it.get("mastery") or [""])[0] if w_it else ""
                p_desc = entries_to_plain_paragraphs((masteries_lookup.get(p_nm) or {}).get("entries") or []) if p_nm else ""
                if p_nm and p_desc:
                    chosen_lines.append(f"• {wm_n} ({p_nm}): {p_desc}")
                elif p_nm:
                    chosen_lines.append(f"• {wm_n} ({p_nm})")
                else:
                    chosen_lines.append(f"• {wm_n}")
            if chosen_lines:
                cf_desc = f"{cf_desc}\n\nChosen Weapon Masteries:\n" + "\n".join(chosen_lines)

        cf_lvl = int(cf.get("level") or 1)
        fid = add_feature_integrant(cf_name, cf_desc, "Class", class_features_order, parent_level=cf_lvl)
        if cf_name.lower() in ("spellcasting", "pact magic") and not spellcasting_parent_feat_id:
            spellcasting_parent_feat_id = fid

    # Class Resource Integrant (Magical Cunning, Second Wind, Rage, Bardic Inspiration, etc.)
    cha_mod = int((breakdown.get("cha") or {}).get("mod") or 0)
    int_mod = int((breakdown.get("int") or {}).get("mod") or 0)
    class_res_map: dict[str, tuple[str, int]] = {
        "Barbarian": ("Rage", 2 if lvl < 3 else (3 if lvl < 6 else (4 if lvl < 12 else (5 if lvl < 17 else 6)))),
        "Bard": ("Bardic Inspiration", max(1, cha_mod)),
        "Cleric": ("Channel Divinity", 2 if lvl < 6 else (3 if lvl < 18 else 4)),
        "Druid": ("Wild Shape", 2 if lvl < 6 else (3 if lvl < 17 else 4)),
        "Fighter": ("Second Wind", 2 if lvl < 4 else (3 if lvl < 10 else 4)),
        "Monk": ("Focus Points", lvl if lvl >= 2 else 1),
        "Paladin": ("Lay on Hands", lvl * 5),
        "Ranger": ("Favored Enemy", 2 if lvl < 5 else (3 if lvl < 9 else (4 if lvl < 13 else (5 if lvl < 17 else 6)))),
        "Sorcerer": ("Sorcery Points", lvl if lvl >= 2 else 1),
        "Warlock": ("Magical Cunning", 1),
        "Wizard": ("Arcane Recovery", 1),
        "Artificer": ("Flash of Genius", max(1, int_mod) if lvl >= 7 else pb),
    }
    if cls_name in class_res_map:
        res_label, res_max = class_res_map[cls_name]
        if res_max > 0:
            res_id = put_integrant({
                "builderIteration": iter_id,
                "compendiumPageID": class_id,
                "maxValueFormula": {"flatValue": res_max},
                "name": res_label,
                "parentID": lvl1_id,
                "recordName": res_label,
                "recoveryRate": {"Long Rest": {"type": "Full"}},
                "source": "Class",
                "sourceID": class_id,
                "type": "Resource",
                "value": res_max,
            })
            append_child(lvl1_id, res_id)
            resource_order.append(res_id)

    # --- 6. Weapon Masteries, Inventory, Armor AC, Special AC Effect & Weapon Attacks ---
    comp_weapons_by_lower: dict[str, dict[str, Any]] = {}
    default_items_by_mastery: dict[str, list[str]] = {m_k: [] for m_k in masteries_lookup}
    seen_def_items: dict[str, set[str]] = {m_k: set() for m_k in masteries_lookup}

    for comp_it in compendium.get("items") or []:
        if not comp_it.get("isWeapon"):
            continue
        w_nm = str(comp_it.get("name") or "").strip()
        if not w_nm:
            continue
        if w_nm.lower() not in comp_weapons_by_lower or not comp_it.get("isMagic"):
            comp_weapons_by_lower[w_nm.lower()] = comp_it
        if not comp_it.get("isMagic"):
            for raw_m in comp_it.get("mastery") or []:
                m_clean = str(raw_m).split("|")[0].strip()
                if m_clean in default_items_by_mastery and w_nm.lower() not in seen_def_items[m_clean]:
                    seen_def_items[m_clean].add(w_nm.lower())
                    default_items_by_mastery[m_clean].append(w_nm)

    has_psychic_blades = (sub_name.strip().lower() == "soulknife" and lvl >= 3) or any(
        str(cf.get("name") or "").strip().lower() == "psychic blades"
        for cf in (sh.get("unlockedFeatures") or [])
    )

    has_dueling = any((af.get("feat") or {}).get("name") == "Dueling" for af in (sh.get("activeFeats") or []))
    has_pact_blade = any(
        (ao.get("opt") or {}).get("id") == "pact of the blade|xphb"
        for ao in (sh.get("activeOptionalFeatures") or [])
    )

    # Merge identical inventory stacks to guarantee zero duplicate item entries
    raw_inv_list = list(sh.get("inventory") or [])
    if has_psychic_blades and "psychic blade" in comp_weapons_by_lower:
        already_has_pb = any(
            str((ri.get("item") or {}).get("name") or "").strip().lower() == "psychic blade"
            for ri in raw_inv_list
        )
        if not already_has_pb:
            raw_inv_list.append({
                "uid": "soulknife-psychic-blade",
                "qty": 1,
                "equipped": True,
                "attuned": False,
                "item": comp_weapons_by_lower["psychic blade"],
            })

    merged_inv_map: dict[tuple[str, bool, bool], dict[str, Any]] = {}
    inv_list: list[dict[str, Any]] = []
    for raw_i in raw_inv_list:
        it_obj = raw_i.get("item") or {}
        if not it_obj:
            continue
        ikey = (
            str(it_obj.get("id") or it_obj.get("name") or "").strip().lower(),
            bool(raw_i.get("equipped")),
            bool(raw_i.get("attuned")),
        )
        if ikey in merged_inv_map:
            merged_inv_map[ikey]["qty"] = int(merged_inv_map[ikey].get("qty") or 1) + int(raw_i.get("qty") or 1)
        else:
            cloned_i = dict(raw_i)
            cloned_i["qty"] = int(raw_i.get("qty") or 1)
            merged_inv_map[ikey] = cloned_i
            inv_list.append(cloned_i)

    # Determine mastered weapons & active Weapon Mastery properties (matching Soldrac Xiltyn 2024 schema)
    wm_slots_count = int(sh.get("maxMasteries") or 0)
    if "activeMasteries" in sh:
        raw_mastery_choices = _dedup_ci(list(sh.get("activeMasteries") or []))
    elif wm_slots_count > 0:
        raw_mastery_choices = _dedup_ci(list(char.get("weaponMasteries") or []))[:wm_slots_count]
    else:
        raw_mastery_choices = []

    if not raw_mastery_choices and wm_slots_count > 0:
        # Fallback: infer up to maxMasteries mastered weapons from equipped/carried weapons
        for inv_entry in inv_list:
            it_w = inv_entry.get("item") or {}
            if it_w.get("isWeapon") and (it_w.get("mastery") or []):
                w_n = str(it_w.get("name") or "").strip()
                if w_n and w_n.lower() not in [x.lower() for x in raw_mastery_choices]:
                    raw_mastery_choices.append(w_n)
                    if len(raw_mastery_choices) >= wm_slots_count:
                        break

    if has_psychic_blades and "psychic blade" not in [x.lower() for x in raw_mastery_choices]:
        raw_mastery_choices.append("Psychic Blade")

    active_masteries = [m.lower() for m in raw_mastery_choices]
    unlocked_mastery_props: list[str] = []
    seen_known_weapons: set[str] = set()

    for choice_str in raw_mastery_choices:
        low_c = choice_str.lower()
        w_match = comp_weapons_by_lower.get(low_c)
        if w_match:
            canon_w = str(w_match.get("name") or choice_str).strip()
            if canon_w.lower() not in seen_known_weapons:
                seen_known_weapons.add(canon_w.lower())
                put_integrant({
                    "builderDisplayName": f"{canon_w} Mastery",
                    "compendiumPageID": gen_int_id(24),
                    "customSourceText": "Compendium",
                    "known": {canon_w: "[]"},
                    "name": f"{canon_w} Weapon Mastery Known",
                    "recordName": f"{canon_w} Weapon Mastery Known",
                    "source": "",
                    "type": "Weapon Mastery Known",
                })
            for raw_mp in w_match.get("mastery") or []:
                mp_clean = str(raw_mp).split("|")[0].strip()
                if mp_clean in masteries_lookup:
                    if canon_w.lower() not in seen_def_items[mp_clean]:
                        seen_def_items[mp_clean].add(canon_w.lower())
                        default_items_by_mastery[mp_clean].append(canon_w)
                    if mp_clean not in unlocked_mastery_props:
                        unlocked_mastery_props.append(mp_clean)
        else:
            # Handle case where a mastery property name itself (e.g. 'Vex', 'Nick') was provided
            prop_match = next((mk for mk in masteries_lookup if mk.lower() == low_c), None)
            if prop_match and prop_match not in unlocked_mastery_props:
                unlocked_mastery_props.append(prop_match)

    for mp_name in unlocked_mastery_props:
        mp_obj = masteries_lookup.get(mp_name) or {}
        mp_desc = entries_to_plain_paragraphs(mp_obj.get("entries") or [])
        wm_int_id = put_integrant({
            "active": True,
            "applies": WM_APPLIES_MAP.get(mp_name, "On Hit"),
            "compendiumPageID": gen_int_id(24),
            "customSourceText": "Compendium",
            "defaultItems": jdump(default_items_by_mastery.get(mp_name) or []),
            "description": mp_desc,
            "name": mp_name,
            "recordName": mp_name,
            "source": "",
            "type": "Weapon Mastery",
        })
        weapon_mastery_order.append(wm_int_id)

    melee_equipped_cnt = sum(
        1
        for i in inv_list
        if i.get("equipped") and (i.get("item") or {}).get("isWeapon") and not (i.get("item") or {}).get("isRanged")
    )

    expected_r20_base_ac = 10 + dex_mod
    expected_r20_shield_bonus = 0
    has_equipped_body_armor = False

    str_mod = int((breakdown.get("str") or {}).get("mod") or 0)

    for inv in inv_list:
        item = inv.get("item") or {}
        if not item:
            continue
        item_name = str(item.get("name") or "Item").strip()
        qty = max(1, int(inv.get("qty") or 1))
        equipped = bool(inv.get("equipped"))
        is_weapon = bool(item.get("isWeapon"))
        is_armor = bool(item.get("isArmor"))
        is_shield = bool(item.get("isShield"))
        is_equippable = is_weapon or is_armor or is_shield or bool(item.get("reqAttune"))

        item_desc = entries_to_plain_paragraphs(item.get("entries") or [])
        w_masteries = item.get("mastery") or []
        if w_masteries and w_masteries[0] in masteries_lookup:
            m_name = w_masteries[0]
            m_desc = entries_to_plain_paragraphs(masteries_lookup[m_name].get("entries") or [])
            item_desc = f"{item_desc}\n\nMastery ({m_name}): {m_desc}".strip()

        val_gp = float(item.get("valueGp") or 0)
        if val_gp >= 1:
            cost_str = f"{int(val_gp) if val_gp.is_integer() else val_gp} GP"
        elif val_gp >= 0.1:
            cost_str = f"{int(round(val_gp * 10))} SP"
        elif val_gp > 0:
            cost_str = f"{int(round(val_gp * 100))} CP"
        else:
            cost_str = ""

        item_fields: dict[str, Any] = {
            "cost": cost_str,
            "description": item_desc,
            "equipData": {"equippable": True, "equipped": equipped} if is_equippable else {"equippable": False},
            "name": item_name,
            "quantity": qty,
            "rarity": str(item.get("rarity") or "").capitalize() if item.get("rarity") not in (None, "none") else "",
            "recordName": item_name,
            "source": "Custom",
            "tempShopData": {"compendiumUrl": "", "useCompendiumLink": False},
            "type": "Item",
            "weight": float(item.get("weight") or 0),
        }

        if is_armor and not is_shield:
            arm_type_raw = str(item.get("armorType") or item.get("type") or "Light").strip().lower()
            if arm_type_raw in ("heavy", "ha"):
                arm_cat = "Heavy"
                arm_ab = "None"
            elif arm_type_raw in ("medium", "ma"):
                arm_cat = "Medium"
                arm_ab = "Dexterity"
            else:
                arm_cat = "Light"
                arm_ab = "Dexterity"
            armor_data: dict[str, Any] = {
                "ability": arm_ab,
                "category": arm_cat,
                "type": item_name,
            }
            if arm_cat == "Medium":
                armor_data["maxAbilityBonus"] = 2
            item_fields["armorData"] = armor_data
        elif is_shield:
            item_fields["armorData"] = {
                "category": "Shield",
                "type": "Shield",
            }
        elif is_weapon:
            props = list(item.get("properties") or [])
            is_ranged = bool(item.get("isRanged"))
            is_martial = str(item.get("weaponCategory") or "").lower() == "martial"
            item_fields["properties"] = jdump(props)
            item_fields["weaponData"] = {
                "category": "Ranged" if is_ranged else "Melee",
                "training": "Martial" if is_martial else "Simple",
                "type": item_name,
            }

        item_id = put_integrant(item_fields)
        if is_equippable:
            equipment_order.append(item_id)
        else:
            possessions_order.append(item_id)

        # Attach Armor / Shield AC child integrant
        if is_armor and not is_shield:
            base_arm_ac = int(item.get("ac") or 11) + int(item.get("bonusAc") or 0)
            ac_child_id = put_integrant({
                "calculation": "Set Base",
                "cascades": {item_id: jdump(["Equip"])},
                "defaultAbility": False,
                "name": f"{item_name} AC",
                "parentID": item_id,
                "recordName": f"{item_name} AC",
                "source": "Armor",
                "sourceID": item_id,
                "type": "Armor Class",
                "valueFormula": {"flatValue": base_arm_ac},
            })
            append_child(item_id, ac_child_id)
            if equipped and not has_equipped_body_armor:
                has_equipped_body_armor = True
                arm_cat = item_fields["armorData"]["category"]
                if arm_cat == "Heavy":
                    expected_r20_base_ac = base_arm_ac
                elif arm_cat == "Medium":
                    expected_r20_base_ac = base_arm_ac + min(2, dex_mod)
                else:
                    expected_r20_base_ac = base_arm_ac + dex_mod
        elif is_shield:
            sh_ac = int(item.get("ac") or 2) + int(item.get("bonusAc") or 0)
            ac_child_id = put_integrant({
                "calculation": "Modify",
                "cascades": {item_id: jdump(["Equip"])},
                "defaultAbility": False,
                "name": f"{item_name} AC",
                "parentID": item_id,
                "recordName": f"{item_name} AC",
                "source": "Armor",
                "sourceID": item_id,
                "type": "Armor Class",
                "valueFormula": {"flatValue": sh_ac},
            })
            append_child(item_id, ac_child_id)
            if equipped:
                expected_r20_shield_bonus += sh_ac

        # Attach Weapon Attack + Damage child integrants
        if is_weapon:
            props = list(item.get("properties") or [])
            is_finesse = "Finesse" in props
            is_ranged = bool(item.get("isRanged"))
            ab_short = "dex" if (is_ranged or (is_finesse and dex_mod > str_mod)) else "str"
            if not is_ranged and has_pact_blade and cha_mod > int((breakdown.get(ab_short) or {}).get("mod") or 0):
                ab_short = "cha"
            ab_cap_lookup = {"str": "Strength", "dex": "Dexterity", "cha": "Charisma"}
            ab_cap = ab_cap_lookup[ab_short]

            magic_b = int(item.get("bonusWeapon") or 0)
            dueling_b = 2 if (has_dueling and not is_ranged and "Two-Handed" not in props and melee_equipped_cnt == 1) else 0
            d_cnt, d_faces, d_flat = parse_dice_expr(item.get("dmg1") or "1d4")
            total_flat_dmg = d_flat + magic_b + dueling_b
            dmg_type = str(item.get("dmgType") or "Slashing").capitalize()
            rng_str = str(item.get("range") or ("80/320 ft." if is_ranged else "5 ft."))

            atk_desc = ""
            if w_masteries:
                m_n = w_masteries[0]
                is_unlocked = any(m_n.lower() == x or item_name.lower() == x for x in active_masteries)
                if is_unlocked and m_n in masteries_lookup:
                    m_d = entries_to_plain_paragraphs(masteries_lookup[m_n].get("entries") or [])
                    atk_desc = f"Mastery ({m_n}): {m_d}"

            is_martial = str(item.get("weaponCategory") or "").lower() == "martial"
            prof_wps_low = {str(x).lower() for x in (cls_obj.get("weaponProficiencies") or [])}
            is_w_prof = (
                ("martial" in prof_wps_low or "martial weapons" in prof_wps_low) if is_martial
                else ("simple" in prof_wps_low or "simple weapons" in prof_wps_low)
            ) or any(item_name.lower() in pw for pw in prof_wps_low) or has_pact_blade

            atk_inner: dict[str, Any] = {
                "abilityBonus": ab_cap,
                "type": "Ranged" if is_ranged else "Melee",
            }
            if is_w_prof:
                atk_inner["proficiencyLevel"] = "Proficient"
            if magic_b:
                atk_inner["bonus"] = magic_b

            atk_payload: dict[str, Any] = {
                "actionType": "Action",
                "attack": atk_inner,
                "cascades": {item_id: jdump(["Equip"])},
                "description": atk_desc,
                "name": item_name,
                "parentID": item_id,
                "range": rng_str,
                "recordName": f"{item_name} Attack",
                "source": "Item",
                "sourceID": item_id,
                "type": "Attack",
            }
            atk_id = put_integrant(atk_payload)
            append_child(item_id, atk_id)
            if equipped and atk_id not in attack_order:
                attack_order.append(atk_id)

            dmg_payload: dict[str, Any] = {
                "_diceCount": d_cnt,
                "ability": "auto",
                "cascades": {item_id: jdump(["Equip"])},
                "critDiceSize": "",
                "damageType": dmg_type,
                "diceSize": d_faces,
                "name": f"{item_name} Damage",
                "overrideCrit": False,
                "parentID": atk_id,
                "recordName": f"{item_name} Damage",
                "source": "Item",
                "sourceID": item_id,
                "type": "Damage",
            }
            if total_flat_dmg != 0:
                dmg_payload["_bonus"] = total_flat_dmg
            dmg_id = put_integrant(dmg_payload)
            append_child(atk_id, dmg_id)

    # Active AC Effect when character has unarmored/special AC (Infernal Bulwark, Armor of Shadows, Defense, etc.)
    expected_total_r20_ac = expected_r20_base_ac + expected_r20_shield_bonus
    ac_diff = ac_val - expected_total_r20_ac
    if ac_diff != 0:
        ac_label = str(sh.get("acFormula") or sh.get("acFormulaName") or "Special AC Calculation").strip()
        eff_id = put_integrant({
            "_active": True,
            "category": "[]",
            "description": f"Adjusts Armor Class to match {ac_label} (Total AC {ac_val}).",
            "diceValue": "",
            "label": ac_label,
            "name": ac_label,
            "source": "Custom",
            "type": "Effect",
        })
        effect_order.append(eff_id)
        eff_ac_id = put_integrant({
            "calculation": "Modify",
            "defaultAbility": False,
            "label": "Armor Class Modifier",
            "name": "Armor Class Modifier",
            "parentID": eff_id,
            "type": "Armor Class",
            "valueFormula": {
                "ability": {"ability": "Strength", "add": False},
                "classLevel": {"add": False, "className": cls_name},
                "flatValue": ac_diff,
                "level": {"add": False},
                "proficiency": {"add": False},
                "round": "Down",
            },
        })
        append_child(eff_id, eff_ac_id)

    # --- 7. Spellcasting, Spell Slots & Spells (Strictly Deduplicated) ---
    sc = sh.get("spellcasting")
    sp_lookup = {s["id"]: s for s in (compendium.get("spells") or [])}
    spells_by_norm_name: dict[str, list[Any]] = {}
    seen_sp_ids: set[str] = set()

    for gs in sh.get("grantedSpells") or []:
        sp_obj = gs.get("spell") or {}
        sp_id = str(sp_obj.get("id") or "").strip().lower()
        sp_nm = str(sp_obj.get("name") or "").strip().lower()
        if not sp_nm:
            continue
        src_lbl = str(gs.get("sourceLabel") or "").strip()
        if sp_nm in spells_by_norm_name:
            prev_lbl = spells_by_norm_name[sp_nm][1]
            if src_lbl and src_lbl not in prev_lbl:
                spells_by_norm_name[sp_nm][1] = f"{prev_lbl} · {src_lbl}" if prev_lbl else src_lbl
            continue
        seen_sp_ids.add(sp_id)
        spells_by_norm_name[sp_nm] = [sp_obj, src_lbl]

    for cid in list(char.get("selectedCantripIds") or []) + list(char.get("preparedSpellIds") or []):
        if cid in sp_lookup and cid.lower() not in seen_sp_ids:
            sp_obj = sp_lookup[cid]
            sp_nm = str(sp_obj.get("name") or "").strip().lower()
            if sp_nm and sp_nm not in spells_by_norm_name:
                seen_sp_ids.add(cid.lower())
                spells_by_norm_name[sp_nm] = [sp_obj, ""]

    spells_to_export: list[tuple[dict[str, Any], str]] = [
        (pair[0], pair[1]) for pair in spells_by_norm_name.values()
    ]

    spell_display_order: dict[str, list[str]] = {str(i): [] for i in range(10)}
    current_by_level = {w: 0 for w in LEVEL_WORDS.values()}
    current_pact_by_level = {w: 0 for w in LEVEL_WORDS.values()}
    spellcastings_list: list[dict[str, Any]] = []

    ab_cap_by_short = {k: cap for k, _, cap in ABILITY_MAP}
    sp_ab_key = (sc or {}).get("ability") or "cha"
    sp_ab_cap = ab_cap_by_short.get(sp_ab_key, "Charisma")

    has_agonizing = any(
        "agonizing blast" in str((ao.get("opt") or {}).get("name") or "").lower()
        for ao in (sh.get("activeOptionalFeatures") or [])
    )

    if sc or spells_to_export:
        prog = str((sc or {}).get("progression") or ("pact" if cls_name == "Warlock" else "full")).lower()
        caster_type = prog if prog in ("full", "half", "third", "pact") else "full"
        sc_parent = spellcasting_parent_feat_id or lvl1_id

        sc_int_id = put_integrant({
            "ability": sp_ab_cap,
            "builderIteration": iter_id,
            "casterType": caster_type,
            "compendiumPageID": class_id,
            "name": cls_name,
            "overviewDisplay": True,
            "parentID": sc_parent,
            "recordName": f"{cls_name} {sp_ab_cap} Spellcasting",
            "source": "Class",
            "sourceID": class_id,
            "type": "Spellcasting",
        })
        append_child(sc_parent, sc_int_id)
        spellcastings_list.append({
            "id": sc_int_id,
            "name": cls_name,
            "checked": True,
        })

        if sc and sc.get("pact"):
            p_lvl = max(1, min(9, int(sc["pact"].get("level") or 1)))
            p_cnt = max(1, int(sc["pact"].get("slots") or 1))
            current_pact_by_level[LEVEL_WORDS[p_lvl]] = p_cnt

            slot_id = put_integrant({
                "_slotType": "pact",
                "builderIteration": iter_id,
                "calculation": "Set Base",
                "compendiumPageID": class_id,
                "name": f"{cls_name} Level {p_lvl} Spell Slot",
                "parentID": sc_parent,
                "recordName": f"{cls_name} Level {p_lvl} Spell Slot",
                "source": "Class",
                "sourceID": class_id,
                "spellLevel": p_lvl,
                "type": "Spell Slot",
                "valueFormula": {"flatValue": p_cnt},
            })
            append_child(sc_parent, slot_id)

            rest_disp_id = put_integrant({
                "builderIteration": iter_id,
                "compendiumPageID": class_id,
                "description": "You regain all expended Pact Magic spell slots when you finish a Short or Long Rest.",
                "name": "Pact Magic",
                "parentID": sc_parent,
                "recordName": "Pact Magic Rest Display",
                "restType": jdump(["Long Rest", "Short Rest"]),
                "source": "Class",
                "sourceID": class_id,
                "type": "Rest Display",
            })
            append_child(sc_parent, rest_disp_id)
        elif sc and sc.get("slots"):
            for s_idx, raw_cnt in enumerate(sc["slots"][:9]):
                cnt = int(raw_cnt or 0)
                s_lvl = s_idx + 1
                if cnt > 0:
                    current_by_level[LEVEL_WORDS[s_lvl]] = cnt
                    slot_id = put_integrant({
                        "builderIteration": iter_id,
                        "calculation": "Set Base",
                        "compendiumPageID": class_id,
                        "name": f"{cls_name} Level {s_lvl} Spell Slots",
                        "parentID": sc_parent,
                        "recordName": f"{cls_name} Level {s_lvl} Spell Slots",
                        "source": "Class",
                        "sourceID": class_id,
                        "spellLevel": s_lvl,
                        "type": "Spell Slot",
                        "valueFormula": {"flatValue": cnt},
                    })
                    append_child(sc_parent, slot_id)

        prep_max = int((sc or {}).get("preparedMax") or len([s for s, lbl in spells_to_export if int(s.get("level") or 0) > 0 and not lbl]))
        if prep_max > 0:
            prep_id = put_integrant({
                "builderIteration": iter_id,
                "calculation": "Modify",
                "compendiumPageID": class_id,
                "name": f"{cls_name} Spells Prepared",
                "parentID": sc_parent,
                "recordName": f"{cls_name} Spells Prepared",
                "source": "Class",
                "sourceID": class_id,
                "type": "Prepared Spell Slot",
                "valueFormula": {"flatValue": prep_max},
            })
            append_child(sc_parent, prep_id)

        for sp, innate_label in spells_to_export:
            sp_lvl = max(0, min(9, int(sp.get("level") or 0)))
            sp_name = str(sp.get("name") or "Spell").strip()
            comp_str = sp.get("components") or ""
            has_v = "V" in comp_str
            has_s = "S" in comp_str
            has_m = "M" in comp_str
            mat_match = re.search(r"M\s*\(([^)]+)\)", comp_str)
            mat_txt = mat_match.group(1) if mat_match else ""

            plain_desc = entries_to_plain_paragraphs(sp.get("entries") or [])
            hl_desc = entries_to_plain_paragraphs(sp.get("entriesHigherLevel") or [])
            full_sp_desc = f"{plain_desc}\n\nUsing a Higher-Level Spell Slot. {hl_desc}".strip() if hl_desc else plain_desc

            atk_kind, save_ab, sp_dmg_dice, sp_dmg_type = extract_spell_damage_and_save(plain_desc)
            cast_time = normalize_casting_time(sp.get("time") or "Action")
            is_eb = sp_name.lower() == "eldritch blast"
            is_magic_missile = sp_name.lower() == "magic missile"

            comps_obj: dict[str, Any] = {
                "material": has_m,
                "somatic": has_s,
                "verbal": has_v,
            }
            if mat_txt:
                comps_obj["materialDescription"] = mat_txt

            sp_fields: dict[str, Any] = {
                "_prepared": True,
                "alwaysPrepared": bool(innate_label),
                "castingTime": cast_time,
                "components": comps_obj,
                "concentration": bool(sp.get("concentration")),
                "description": full_sp_desc,
                "duration": str(sp.get("duration") or "Instantaneous"),
                "level": sp_lvl,
                "name": f"{sp_name} ({innate_label})" if innate_label else sp_name,
                "range": str(sp.get("range") or "Self"),
                "recordName": sp_name,
                "ritual": bool(sp.get("ritual")),
                "school": str(sp.get("school") or "Evocation").capitalize(),
                "source": "",
                "sourceID": class_id,
                "type": "Spell",
            }
            if sp_lvl == 0 and sp_dmg_dice and not is_eb and (atk_kind or save_ab):
                sp_fields["cantripScale"] = "Dice"

            sp_int_id = put_integrant(sp_fields)
            spell_display_order[str(sp_lvl)].append(sp_int_id)

            # Only attach an Attack child when the spell actually makes a Spell Attack roll,
            # forces a Saving Throw (with a valid saveAbility), or is Magic Missile (autoHit).
            # Never emit a "Spell Save" Attack without a `save` object (which crashes Roll20 Beacon!).
            if atk_kind or save_ab or is_magic_missile:
                is_atk_roll = bool(atk_kind) or is_magic_missile
                sp_atk_fields: dict[str, Any] = {
                    "actionType": cast_time if cast_time in ("Action", "Bonus Action", "Reaction") else "Action",
                    "attack": {"type": "Spell Attack" if is_atk_roll else "Spell Save"},
                    "name": sp_name,
                    "parentID": sp_int_id,
                    "range": str(sp.get("range") or "Self"),
                    "recordName": f"{sp_name} Attack",
                    "source": "",
                    "type": "Attack",
                }
                if is_magic_missile:
                    sp_atk_fields["autoHit"] = True
                    sp_atk_fields["repeat"] = 3
                elif not is_atk_roll and save_ab:
                    sp_atk_fields["save"] = {
                        "onFail": f"The target takes {sp_dmg_dice} {sp_dmg_type} Damage." if sp_dmg_dice else "See spell description.",
                        "onSucceed": "See spell description.",
                        "saveAbility": save_ab,
                    }
                if is_eb:
                    sp_atk_fields["repeat"] = 1

                sp_atk_id = put_integrant(sp_atk_fields)
                append_child(sp_int_id, sp_atk_id)

                if sp_dmg_dice:
                    d_cnt, d_faces, d_flat = parse_dice_expr(sp_dmg_dice)
                    sp_dmg_payload: dict[str, Any] = {
                        "_diceCount": d_cnt,
                        "ability": sp_ab_cap if (sp_lvl == 0 and has_agonizing and is_atk_roll) else "none",
                        "critDiceSize": "",
                        "damageType": sp_dmg_type or "Force",
                        "diceSize": d_faces,
                        "name": f"{sp_name} Damage",
                        "overrideCrit": False,
                        "parentID": sp_atk_id,
                        "recordName": f"{sp_name} Damage",
                        "source": "",
                        "type": "Damage",
                    }
                    if d_flat != 0:
                        sp_dmg_payload["_bonus"] = d_flat
                    sp_dmg_id = put_integrant(sp_dmg_payload)
                    append_child(sp_atk_id, sp_dmg_id)

                    if sp_lvl == 0:
                        for cantrip_tier in (5, 11, 17):
                            if is_eb:
                                up_id = put_integrant({
                                    "changeMode": "Add",
                                    "level": cantrip_tier,
                                    "mode": "Specific Character Level",
                                    "name": f"{sp_name} Upcast {cantrip_tier}",
                                    "parentID": sp_atk_id,
                                    "recordName": f"{sp_name} Upcast {cantrip_tier}",
                                    "startingLevel": 0,
                                    "target": "$.repeat",
                                    "type": "Upcasting",
                                    "value": 1,
                                })
                                append_child(sp_atk_id, up_id)
                            else:
                                up_id = put_integrant({
                                    "changeMode": "Add",
                                    "level": cantrip_tier,
                                    "mode": "Specific Character Level",
                                    "name": f"{sp_name} Damage Upcast {cantrip_tier}",
                                    "parentID": sp_dmg_id,
                                    "recordName": f"{sp_name} Damage Upcast {cantrip_tier}",
                                    "startingLevel": 0,
                                    "target": "$._diceCount",
                                    "type": "Upcasting",
                                    "value": 1,
                                })
                                append_child(sp_dmg_id, up_id)

    # --- 8. Biographical, Characteristics & Notes ---
    det = char.get("details") or {}
    characteristics: dict[str, Any] = {"size": size_full}
    if char.get("alignment"):
        characteristics["alignment"] = str(char["alignment"])
    for det_key in ("age", "height", "weight", "eyes", "skin", "hair", "faith"):
        if det.get(det_key):
            characteristics[det_key] = str(det[det_key])

    about_items: dict[str, Any] = {}
    about_char_order: list[str] = []
    for trait_key, label_txt in (
        ("personality", "Personality Traits"),
        ("ideals", "Ideals"),
        ("bonds", "Bonds"),
        ("flaws", "Flaws"),
        ("appearance", "Appearance"),
    ):
        val_txt = str(det.get(trait_key) or "").strip()
        if val_txt:
            aid = gen_int_id(16)
            about_items[aid] = {"name": label_txt, "description": val_txt}
            about_char_order.append(aid)

    notes_dict: dict[str, Any] = {}
    allies_order: list[str] = []
    if str(det.get("allies") or "").strip():
        nid = gen_int_id(16)
        notes_dict[nid] = {
            "arrayPosition": 0,
            "category": "Allies",
            "description": str(det["allies"]).strip(),
            "name": "Allies & Organizations",
            "ui": {"descriptionExpanded": True},
        }
        allies_order.append(nid)

    # --- 9. Assemble Full `store` Object (Exact 26 Sections of dnd2024byroll20) ---
    store_obj: dict[str, Any] = {
        "about": {
            "aboutTabApperancesDisplayOrder": "[]",
            "aboutTabCharacteristicsDisplayOrder": jdump(about_char_order),
            "characteristics": characteristics,
            "aboutItems": about_items,
        },
        "actions": {
            "actionDisplayOrder": "[]",
            "bonusActionDisplayOrder": "[]",
            "freeActionDisplayOrder": "[]",
            "reactionDisplayOrder": "[]",
        },
        "attacks": {
            "attackDisplayOrder": jdump(attack_order),
        },
        "background": {
            "aboutTabBackgroundDisplayOrder": "[]",
        },
        "bastion": {
            "bastionDefenders": "",
            "bastionDescription": "",
            "bastionLevel": 1,
            "characterLink": "",
        },
        "campaignSettings": {
            "lastDefaultsApplied": 0,
        },
        "character": {
            "createdWithBuilder": True,
            "creatureType": creature_type_str,
            "pronouns": "",
        },
        "classLevel": {
            "currentExp": xp_val,
        },
        "currencies": {
            "initialized": True,
        },
        "effects": {
            "effectDisplayOrder": jdump(effect_order),
        },
        "features": {
            "classFeatureDisplayOrder": jdump(class_features_order),
            "featsDisplayOrder": jdump(feats_order),
            "otherDisplayOrder": jdump(other_features_order),
            "speciesTraitsDisplayOrder": jdump(species_traits_order),
        },
        "hitpoints": {
            "currentHP": max_hp,
            "deathSaves": {"failures": 0, "open": False, "successes": 0},
            "tempHP": 0,
        },
        "inspiration": {
            "isInspired": False,
        },
        "integrants": {
            "integrants": integrants,
        },
        "inventory": {
            "equipmentDisplayOrder": jdump(equipment_order),
            "incrementalQuantityEditing": True,
            "otherPossessionsDisplayOrder": jdump(possessions_order),
        },
        "notes": {
            "emptyCategories": "[]",
            "notes": notes_dict,
            "order": {
                "Allies": jdump(allies_order),
                "Enemies": "[]",
                "Organizations": "[]",
                "Titles": "[]",
            },
        },
        "npc": {
            "acNotes": "",
            "challengeRating": "",
            "customXP": "",
            "gear": "",
            "habitat": "",
            "legendaryActionCompendiumNum": 0,
            "legendaryActionSummary": "",
            "mythicActionSummary": "",
            "rollHP": "",
            "treasure": "",
        },
        "resources": {
            "resourceDisplayOrder": jdump(resource_order),
        },
        "rest": {
            "longRestModalData": {
                "dawnResources": True,
                "recoverExhaustion": False,
                "resetHpMax": False,
                "spellManagement": False,
            },
            "shortRestModalData": {
                "autoApplyHealing": True,
                "dawnResources": False,
                "resetHpMax": False,
            },
            "usedHitDiceData": {},
        },
        "settings": {
            "addDexTiebreaker": True,
            "encumbranceType": "Normal",
            "hideCombatHints": False,
            "ignoreCoinWeight": False,
            "isCampaignSettingsSheet": False,
            "layoutState": "Compact",
            "newRules": True,
            "rollDamageAutomatic": True,
            "rolls": {
                "advancedMode": "Normal",
                "mode": "Ask",
                "privacy": "public",
            },
            "showAllCrits": True,
            "showPreparedSpells": True,
            "useConditionTokenSync": False,
        },
        "sheetToSheet": {
            "lastSheetToSheetAcknowledged": 0,
            "stagedLogs": {},
        },
        "spellSlots": {
            "currentByLevel": current_by_level,
            "currentPactByLevel": current_pact_by_level,
            "useSpellSlotOnCast": False,
        },
        "spells": {
            "displayOrder": {k: jdump(v) for k, v in spell_display_order.items()},
            "generalSpellSettings": {
                "defaultToFullscreen": False,
                "showPreparedBar": True,
                "showPreparedSpellsOnly": False,
                "spellcastings": f"$__${jdump(spellcastings_list)}",
                "useSlotAlwaysPrepared": False,
                "useSlotDefault": False,
            },
        },
        "weaponMasteries": {
            "masteryDisplayOrder": jdump(weapon_mastery_order),
        },
        "proficiencies": {},
        "npcEdit": {},
    }

    # --- 10. Assemble `builder` Object ---
    builder_obj: dict[str, Any] = {
        "abilities": {
            "assignAllToggled": False,
            "generationMethod": "Manual",
            "hasVisited": True,
            "isUsingTCERulesASI": False,
            "rolledArray": "-1, -1, -1, -1, -1, -1",
        },
        "about": {"hasVisited": True},
        "background": {"hasVisited": True},
        "class": {"hasVisited": True},
        "customBackground": copy.deepcopy(defaults["customBackground"]),
        "customClass": copy.deepcopy(defaults["customClass"]),
        "customSpecies": copy.deepcopy(defaults["customSpecies"]),
        "customSubclass": copy.deepcopy(defaults["customSubclass"]),
        "decisions": {"allDecisions": {}},
        "equipment": {"hasVisited": True},
        "feats": {"hasVisited": True},
        "finalize": {
            "builderIterations": {
                iter_id: now_ms,
            }
        },
        "hasCompletedOnce": True,
        "isInProgress": False,
        "skills": {"hasVisited": True},
        "species": {"hasVisited": True},
        "spells": {"hasVisited": True},
        "lists": {"localLists": {}},
    }

    # --- 11. Assemble `attribs` Array (Exact Order & Schema of dnd2024byroll20, Zero Duplicates) ---
    attribs: list[dict[str, Any]] = []
    seen_attrib_names: set[str] = set()

    def add_attr(name: str, current: Any, max_val: str = "") -> None:
        if name in seen_attrib_names:
            return
        seen_attrib_names.add(name)
        attribs.append({
            "name": name,
            "current": current,
            "max": max_val,
            "id": gen_r20_push_id("-P0"),
        })

    add_attr("l1mancer_status", " ")
    add_attr("lvup_button_mode", " ")
    add_attr("rtype", "@{advantagetoggle}")
    add_attr("wtype", "@{whispertoggle}")
    add_attr("dtype", "full")
    add_attr("core_die", "1d20")
    add_attr("pb_type", "level")
    add_attr("init_tiebreaker", "@{dexterity}/100")
    add_attr("charname_output", "{{charname=@{character_name}}}")
    add_attr("level_calculations", "on")
    add_attr("encumberance_setting", "on")
    add_attr("simpleinventory", "complex")
    add_attr("simpletraits", "complex")
    add_attr("simpleproficencies", "complex")
    add_attr("npc_name_flag", "{{name=@{npc_name}}}")
    add_attr("ammotracking", "on")
    add_attr("cd_bar1_v", "hp_max")
    add_attr("cd_bar1_m", "hp_max")
    add_attr("cd_bar2_l", "npc_ac")
    add_attr("honor_toggle", "0")
    add_attr("sanity_toggle", "0")
    add_attr("updateId", update_id)
    add_attr("builder", builder_obj)
    add_attr("appState", "sheet")
    add_attr("sheetVersion", 25)
    add_attr("filter_traits_by", "")
    add_attr("showleveler", 0)
    add_attr("invalidXP", 0)
    add_attr("mobile_navigation_toggle", "0")
    add_attr("mobile_segment_switch", "abilities")
    add_attr("hitdieroll", str((hd // 2) or 4))
    add_attr("kingmaker_tab", "nav-tabs-kingmaker--settings")
    for k_attr, k_act in KINGDOM_ACTIONS:
        add_attr(k_attr, f"%{{{char_name}|{k_act}}}")
    add_attr("sheet_version", 1)
    add_attr("version", 4.21)
    add_attr("appliedUpdates", APPLIED_UPDATES_V421)

    for _, full_ab, _ in ABILITY_MAP:
        add_attr(
            f"{full_ab}_save_roll",
            f"@{{wtype}}&{{template:simple}} {{{{rname=^{{{full_ab}-save-u}}}}}} {{{{mod=@{{{full_ab}_save_bonus}}}}}} {{{{r1=[[@{{d20}}+@{{{full_ab}_save_bonus}}@{{pbd_safe}}]]}}}} @{{advantagetoggle}}+@{{{full_ab}_save_bonus}}@{{pbd_safe}}]]}}}} {{{{global=@{{global_save_mod}}}}}} @{{charname_output}}",
        )
    for extra_sv in ("honor", "sanity"):
        add_attr(
            f"{extra_sv}_save_roll",
            f"@{{wtype}}&{{template:simple}} {{{{rname=^{{{extra_sv}-save-u}}}}}} {{{{mod=@{{{extra_sv}_save_bonus}}}}}} {{{{r1=[[@{{d20}}+@{{{extra_sv}_save_bonus}}@{{pbd_safe}}]]}}}} @{{advantagetoggle}}+@{{{extra_sv}_save_bonus}}@{{pbd_safe}}]]}}}} {{{{global=@{{global_save_mod}}}}}} @{{charname_output}}",
        )

    for _, r20_sk, _, _ in SKILL_MAP:
        add_attr(
            f"{r20_sk}_roll",
            f"@{{wtype}}&{{template:simple}} {{{{rname=^{{{r20_sk}-u}}}}}} {{{{mod=@{{{r20_sk}_bonus}}}}}} {{{{r1=[[@{{d20}}+@{{{r20_sk}_bonus}}[Mods]@{{pbd_safe}}]]}}}} @{{advantagetoggle}}+@{{{r20_sk}_bonus}}[Mods]@{{pbd_safe}}]]}}}} {{{{global=@{{global_skill_mod}}}}}} @{{charname_output}}",
        )

    add_attr("global_damage_mod_roll", "")
    add_attr("global_damage_mod_crit", "")
    add_attr("global_damage_mod_type", "")
    add_attr(
        "queryadvantage",
        "{{query=1}} ?{Advantage?|Normal Roll,&#123&#123normal=1&#125&#125 &#123&#123r2=[[0d20|Advantage,&#123&#123advantage=1&#125&#125 &#123&#123r2=[[@{d20}|Disadvantage,&#123&#123disadvantage=1&#125&#125 &#123&#123r2=[[@{d20}}",
    )
    add_attr("stealth_bonus", 0)
    add_attr("other_tool", "")
    add_attr("other_languages", "")
    add_attr("other_armor", "")
    add_attr("other_weapon", "")
    add_attr("other_other", "")
    add_attr("mancer_confirm_flag", 1)
    add_attr("store", store_obj)

    # --- 12. Top-Level Metadata (`custom_meta1`, `blobDefaultToken`, `blobBio`, `blobGmNotes`) ---
    custom_meta1_obj = {
        "hp": {"current": max_hp, "max": max_hp, "temp": 0},
        "ac": {"total": ac_val},
        "currency": [
            {"id": "platinum", "name": "Platinum", "value": pp_val},
            {"id": "gold", "name": "Gold", "value": gp_val},
            {"id": "electrum", "name": "Electrum", "value": ep_val},
            {"id": "silver", "name": "Silver", "value": sp_val},
            {"id": "copper", "name": "Copper", "value": cp_val},
        ],
    }

    avatar_url = str(char.get("portraitUrl") or "")
    if avatar_url and not avatar_url.startswith(("http://", "https://")):
        avatar_url = ""

    default_token_obj = {
        "imgsrc": avatar_url,
        "width": 70,
        "height": 70,
        "layer": "objects",
        "fadeOpacity": 0.3,
        "aura1_radius": "",
        "aura2_radius": "",
        "aura1_square": False,
        "aura2_square": False,
        "aura1_options": "circle",
        "aura2_options": "circle",
        "name": char_name,
        "represents": char_id,
        "showname": True,
        "showplayers_name": False,
        "playersedit_name": True,
        "showplayers_aura1": False,
        "showplayers_aura2": False,
        "playersedit_aura1": True,
        "playersedit_aura2": True,
        "baseOpacity": "1",
        "has_bright_light_vision": False,
        "has_limit_field_of_vision": False,
        "limit_field_of_vision_total": 0,
        "limit_field_of_vision_center": 0,
        "bright_light_vision_distance": None,
        "has_low_light_vision": False,
        "low_light_vision_distance": None,
        "has_night_vision": bool(darkvision_ft > 0),
        "night_vision_distance": darkvision_ft,
        "night_vision_tint": "transparent",
        "night_vision_effect": None,
        "has_limit_field_of_night_vision": False,
        "limit_field_of_night_vision_total": 0,
        "limit_field_of_night_vision_center": 0,
        "emits_bright_light": False,
        "bright_light_distance": 0,
        "has_directional_bright_light": False,
        "directional_bright_light_total": 0,
        "directional_bright_light_center": 0,
        "emits_low_light": False,
        "low_light_distance": 0,
        "light_ui": 0,
        "dim_light_opacity": "0.2",
        "has_directional_dim_light": False,
        "directional_dim_light_total": 0,
        "directional_dim_light_center": 0,
        "showGrid": False,
        "renderAsScenery": False,
        "interactions": {
            "opacity": {"enabled": False, "payload": "0.5", "trigger": "enter"},
            "chat": {"enabled": False, "payload": "", "trigger": "enter"},
        },
        "interactionManualReset": True,
        "interactionTriggered": False,
        "showplayers_bar1": False,
        "playersedit_bar1": True,
        "bar1_num_permission": "editors",
        "bar_location": "above",
        "compact_bar": "standard",
        "bar1_value": str(max_hp),
        "bar1_max": str(max_hp),
        "bar1_link": "hp",
        "showplayers_bar2": False,
        "playersedit_bar2": True,
        "bar2_num_permission": "editors",
        "bar2_value": "1",
        "bar2_max": "1",
        "showplayers_bar3": False,
        "playersedit_bar3": True,
        "bar3_num_permission": "editors",
        "bar3_value": "",
        "bar3_max": "",
        "playersedit_bar4": False,
        "bar4_value": "",
        "bar4_max": "",
    }

    return {
        "schema_version": 1,
        "character": {
            "attributes": {
                "name": char_name,
                "bio": now_ms,
                "gmnotes": now_ms,
                "avatar": avatar_url,
                "inplayerjournals": "all",
                "controlledby": "all",
                "defaulttoken": now_ms,
                "tags": "[]",
                "archived": False,
                "attrorder": "",
                "abilorder": "",
                "mancerdata": "{}",
                "expansion": None,
                "expansioninitials": "",
                "expansionid": None,
                "charactersheetname": "dnd2024byroll20",
                "hidden": False,
                "statusmarkers": "",
                "inParty": False,
                "character_type": "sheet",
                "custom_meta1": jdump(custom_meta1_obj),
                "custom_meta2": "",
                "custom_meta3": "",
                "description": "",
                "id": char_id,
            },
            "attribs": attribs,
            "abilities": [],
            "blobBio": str(det.get("backstory") or ""),
            "blobGmNotes": str(det.get("notes") or ""),
            "blobDefaultToken": jdump(default_token_obj),
        },
    }
