"""
Roll20 D&D 5e OGL Character Sheet Exporter (VTTES / Roll20 schema_version 3).
Generates a 100% compatible Roll20 character JSON matching the exact attribute,
repeating section, attack macro, spell card, and token action schema used in Roll20.
"""
from __future__ import annotations

import json
import re
import secrets
from typing import Any

from scripts.sync_5etools import strip_5e_tags

# Roll20 push ID alphabet WITHOUT underscore so repeating_<section>_<rowId>_<field>
# never splits prematurely on underscores inside row IDs.
R20_SAFE_CHARS = "-0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
R20_SAFE_ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def gen_r20_id(prefix: str = "-OZ") -> str:
    rem = 20 - len(prefix)
    return prefix + "".join(secrets.choice(R20_SAFE_ALNUM) for _ in range(rem))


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
    ("str", "strength", "str"),
    ("dex", "dexterity", "dex"),
    ("con", "constitution", "con"),
    ("int", "intelligence", "int"),
    ("wis", "wisdom", "wis"),
    ("cha", "charisma", "cha"),
]

SKILL_MAP = [
    ("athletics", "athletics", "strength"),
    ("acrobatics", "acrobatics", "dexterity"),
    ("sleight of hand", "sleight_of_hand", "dexterity"),
    ("stealth", "stealth", "dexterity"),
    ("arcana", "arcana", "intelligence"),
    ("history", "history", "intelligence"),
    ("investigation", "investigation", "intelligence"),
    ("nature", "nature", "intelligence"),
    ("religion", "religion", "intelligence"),
    ("animal handling", "animal_handling", "wisdom"),
    ("insight", "insight", "wisdom"),
    ("medicine", "medicine", "wisdom"),
    ("perception", "perception", "wisdom"),
    ("survival", "survival", "wisdom"),
    ("deception", "deception", "charisma"),
    ("intimidation", "intimidation", "charisma"),
    ("performance", "performance", "charisma"),
    ("persuasion", "persuasion", "charisma"),
]

ALIGNMENT_SHORT = {
    "Lawful Good": "LG",
    "Neutral Good": "NG",
    "Chaotic Good": "CG",
    "Lawful Neutral": "LN",
    "Neutral": "N",
    "Chaotic Neutral": "CN",
    "Lawful Evil": "LE",
    "Neutral Evil": "NE",
    "Chaotic Evil": "CE",
    "Unaligned": "Unaligned",
}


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


def extract_spell_damage_and_save(sp: dict[str, Any], plain_desc: str) -> tuple[str, str, str, str]:
    """
    Inspect spell entries to detect if a spell is a Ranged/Melee Spell Attack or Saving Throw
    and extract primary damage dice + damage type for Roll20 spell/attack cards.
    Returns (attack_kind, save_ability, dmg_dice, dmg_type).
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

    return attack_kind, save_ability, dmg_dice, dmg_type


def generate_roll20_json(payload: dict[str, Any], compendium: dict[str, Any]) -> dict[str, Any]:
    char = payload.get("character", {})
    sh = payload.get("computed", {})

    char_old_id = gen_r20_id("-OY")
    char_name = char.get("name") or "Nuevo Aventurero"
    lvl = int(sh.get("level") or char.get("level") or 1)
    pb = int(sh.get("profBonus") or 2)
    hd = int(sh.get("hd") or 8)
    max_hp = int(sh.get("maxHp") or 10)
    ac_val = int(sh.get("ac") or 10)
    speed_val = int(sh.get("speed") or 30)
    init_val = int(sh.get("initiative") or 0)
    passive_wis = int(sh.get("passivePerception") or 10)

    species_obj = sh.get("species") or {}
    cls_obj = sh.get("cls") or {}
    sub_obj = sh.get("subclass") or {}
    bg_obj = sh.get("background") or {}

    cls_name = cls_obj.get("name") or "Fighter"
    sub_name = sub_obj.get("name") or ""
    class_display = f"{sub_name} {cls_name} {lvl}".strip() if sub_name else f"{cls_name} {lvl}"

    species_name = species_obj.get("name") or "Human"
    lineage_str = char.get("speciesLineage") or char.get("speciesAncestry") or ""
    size_code = char.get("speciesSize") or "M"
    size_full = "Small" if size_code == "S" else "Medium"
    creature_types = species_obj.get("creatureTypes") or ["Humanoid"]
    creature_type_str = str(creature_types[0]).capitalize()

    attribs: list[dict[str, Any]] = []
    attr_index_by_name: dict[str, int] = {}
    used_attr_ids: set[str] = {char_old_id}

    def unique_r20_id(prefix: str = "-OZ") -> str:
        cand = gen_r20_id(prefix)
        while cand in used_attr_ids:
            cand = gen_r20_id(prefix)
        used_attr_ids.add(cand)
        return cand

    def add_attr(name: str, current: Any, max_val: Any = "", explicit_id: str | None = None) -> str:
        if name in attr_index_by_name:
            idx = attr_index_by_name[name]
            attribs[idx]["current"] = current
            attribs[idx]["max"] = max_val
            return attribs[idx]["id"]
        aid = explicit_id or unique_r20_id()
        used_attr_ids.add(aid)
        attr_index_by_name[name] = len(attribs)
        attribs.append({
            "name": name,
            "current": current,
            "max": max_val,
            "id": aid,
        })
        return aid

    # --- 1. Core Sheet Version & Configuration Flags ---
    add_attr("filter_traits_by", "")
    add_attr("hitdieroll", str(hd))
    add_attr("showleveler", 0)
    add_attr("invalidXP", 0)
    add_attr("version", 4.21)
    add_attr("appliedUpdates", APPLIED_UPDATES_V421)
    add_attr("sheet_version", 1)
    add_attr("mancer_confirm_flag", "")
    add_attr("mancer_cancel", "on")
    add_attr("l1mancer_status", "completed")
    add_attr("options-class-selection", "0")
    add_attr("tab", "core")
    add_attr("dtype", "full")
    add_attr("rtype", "@{advantagetoggle}")
    add_attr("advantagetoggle", "{{query=1}} {{normal=1}} {{r2=[[0d20")
    add_attr(
        "queryadvantage",
        "{{query=1}} ?{Advantage?|Normal Roll,&#123&#123normal=1&#125&#125 &#123&#123r2=[[0d20|Advantage,&#123&#123advantage=1&#125&#125 &#123&#123r2=[[@{d20}|Disadvantage,&#123&#123disadvantage=1&#125&#125 &#123&#123r2=[[@{d20}}",
    )
    add_attr("pbd_safe", "")
    add_attr("global_damage_mod_roll", "")
    add_attr("global_damage_mod_crit", "")
    add_attr("global_damage_mod_type", "")
    add_attr("global_damage_mod_flag", "0")
    add_attr("global_skill_mod_flag", "0")
    add_attr("global_skill_mod", "")
    add_attr("armorwarningflag", "hide")
    add_attr("customacwarningflag", "hide")

    # --- 2. Identity, Class, Species, Background & Vitals ---
    add_attr("class", cls_name)
    add_attr("subclass", sub_name)
    add_attr("class_display", class_display)
    add_attr("level", lvl)
    add_attr("base_level", str(lvl))
    add_attr("experience", str(char.get("xp") or 0))
    add_attr("race", species_name)
    add_attr("subrace", lineage_str)
    add_attr("race_display", f"{species_name} ({lineage_str})" if lineage_str else species_name)
    add_attr("background", bg_obj.get("name") or "")
    add_attr("alignment", ALIGNMENT_SHORT.get(char.get("alignment", ""), char.get("alignment", "")))
    add_attr("size", size_full)
    add_attr("creaturetype", creature_type_str)
    add_attr("speed", str(speed_val))
    add_attr("ac", str(ac_val))
    add_attr("initiative_bonus", init_val)
    add_attr("pb", str(pb))
    add_attr("passive_wisdom", passive_wis)
    add_attr("hit_dice", str(lvl), lvl)
    add_attr("hitdietype", str(hd))
    add_attr("cust_hitdietype", str(hd))
    add_attr("hitdie_final", "@{hitdietype}")

    hp_attr_id = add_attr("hp", str(max_hp), str(max_hp))

    # Jack of All Trades (Bard Lv 2+)
    is_jack = cls_name == "Bard" and lvl >= 2
    jack_val = pb // 2 if is_jack else 0
    add_attr("jack", jack_val if is_jack else "0")
    add_attr("jack_bonus", f"+{jack_val}" if is_jack else "")
    add_attr("jack_attr", f"+{jack_val}@{{pbd_safe}}" if is_jack else "")
    if is_jack:
        add_attr("jack_of_all_trades", "@{jack}")

    # --- 3. Ability Scores & Saving Throws ---
    breakdown = sh.get("breakdown") or {}
    saves = sh.get("savingThrows") or {}

    for short_k, full_name, npc_short in ABILITY_MAP:
        bd = breakdown.get(short_k) or {"total": 10, "mod": 0}
        score_val = int(bd.get("total", 10))
        mod_val = int(bd.get("mod", 0))
        sv = saves.get(short_k) or {"proficient": False, "total": mod_val}
        sv_prof = bool(sv.get("proficient"))
        sv_total = int(sv.get("total", mod_val))

        add_attr(f"{full_name}_base", str(score_val))
        add_attr(f"{full_name}_flag", 0)
        add_attr(full_name, score_val)
        add_attr(f"{full_name}_mod", mod_val)
        add_attr(f"npc_{npc_short}_negative", 1 if mod_val < 0 else 0)
        add_attr(f"{full_name}_save_bonus", sv_total)
        add_attr(f"{full_name}_save_prof", "(@{pb})" if sv_prof else "0")
        add_attr(
            f"{full_name}_save_roll",
            f"@{{wtype}}&{{template:simple}} {{{{rname=^{{{full_name}-save-u}}}}}} {{{{mod=@{{{full_name}_save_bonus}}}}}} {{{{r1=[[@{{d20}}+@{{{full_name}_save_bonus}}@{{pbd_safe}}]]}}}} @{{advantagetoggle}}+@{{{full_name}_save_bonus}}@{{pbd_safe}}]]}}}} {{{{global=@{{global_save_mod}}}}}} @{{charname_output}}",
        )

    for extra_sv in ("honor", "sanity"):
        add_attr(f"{extra_sv}_save_bonus", 0)
        add_attr(
            f"{extra_sv}_save_roll",
            f"@{{wtype}}&{{template:simple}} {{{{rname=^{{{extra_sv}-save-u}}}}}} {{{{mod=@{{{extra_sv}_save_bonus}}}}}} {{{{r1=[[@{{d20}}+@{{{extra_sv}_save_bonus}}@{{pbd_safe}}]]}}}} @{{advantagetoggle}}+@{{{extra_sv}_save_bonus}}@{{pbd_safe}}]]}}}} {{{{global=@{{global_save_mod}}}}}} @{{charname_output}}",
        )
    add_attr("death_save_bonus", 0)
    add_attr(
        "death_save_roll",
        "@{wtype}&{template:simple} {{rname=^{death-save-u}}} {{mod=@{death_save_bonus}}} {{r1=[[@{d20}+@{death_save_bonus}@{pbd_safe}]]}} @{advantagetoggle}+@{death_save_bonus}@{pbd_safe}]]}} {{global=@{global_save_mod}}} @{charname_output}",
    )

    # --- 4. All 18 Skills ---
    skills_computed = sh.get("skills") or {}
    for sk_key, r20_sk, ab_full in SKILL_MAP:
        sk_data = skills_computed.get(sk_key) or {}
        sk_total = int(sk_data.get("total", 0))
        is_prof = bool(sk_data.get("proficient"))
        is_exp = bool(sk_data.get("expertise"))

        ab_short = ab_full[:3]
        if ab_full == "strength":
            ab_short = "str"
        elif ab_full == "dexterity":
            ab_short = "dex"
        elif ab_full == "constitution":
            ab_short = "con"
        elif ab_full == "intelligence":
            ab_short = "int"
        elif ab_full == "wisdom":
            ab_short = "wis"
        elif ab_full == "charisma":
            ab_short = "cha"
        ab_mod_val = int((breakdown.get(ab_short) or {}).get("mod", 0))
        prof_part = sk_total - ab_mod_val

        add_attr(f"{r20_sk}_bonus", sk_total)
        add_attr(f"{r20_sk}_type", "2" if is_exp else "1")
        add_attr(f"{r20_sk}_prof", f"(@{{pb}}*@{{{r20_sk}_type}})" if is_prof else "0")

        roll_parts = []
        if prof_part != 0:
            sign_p = f"+{prof_part}" if prof_part > 0 else f"{prof_part}"
            roll_parts.append(f"{sign_p}[Proficiency]")
        if ab_mod_val != 0:
            sign_a = f"+{ab_mod_val}" if ab_mod_val > 0 else f"{ab_mod_val}"
            roll_parts.append(f"{sign_a}[{ab_full}]")
        mod_expr = "".join(roll_parts)

        add_attr(
            f"{r20_sk}_roll",
            f"@{{wtype}}&{{template:simple}} {{{{rname=^{{{r20_sk}-u}}}}}} {{{{mod=@{{{r20_sk}_bonus}}}}}} {{{{r1=[[@{{d20}}{mod_expr}@{{pbd_safe}}]]}}}} @{{advantagetoggle}}{mod_expr}@{{pbd_safe}}]]}}}} {{{{global=@{{global_skill_mod}}}}}} @{{charname_output}}",
        )

    # --- 5. Languages, Tools & Proficiencies (Strictly Deduplicated) ---
    def _dedup_ci(seq: list[Any]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for x in seq:
            s = str(x or "").strip()
            if s and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
        return out

    langs = _dedup_ci(char.get("languages") or ["Common"]) or ["Common"]
    tools_list = _dedup_ci(sh.get("grantedTools") or [])
    armor_profs = _dedup_ci(cls_obj.get("armorProficiencies") or [])
    weapon_profs = _dedup_ci(cls_obj.get("weaponProficiencies") or [])

    add_attr("other_languages", ", ".join(langs))
    add_attr("other_armor", ", ".join(armor_profs))
    add_attr("other_weapon", ", ".join(weapon_profs))
    add_attr("other_tool", ", ".join(tools_list))

    for lang in langs:
        rid = gen_r20_id()
        add_attr(f"repeating_proficiencies_{rid}_prof_type", "LANGUAGE")
        add_attr(f"repeating_proficiencies_{rid}_name", lang)
        add_attr(f"repeating_proficiencies_{rid}_options-flag", "0")

    for arm in armor_profs:
        rid = gen_r20_id()
        add_attr(f"repeating_proficiencies_{rid}_prof_type", "ARMOR")
        add_attr(f"repeating_proficiencies_{rid}_name", arm)
        add_attr(f"repeating_proficiencies_{rid}_options-flag", "0")

    for wp in weapon_profs:
        rid = gen_r20_id()
        add_attr(f"repeating_proficiencies_{rid}_prof_type", "WEAPON")
        add_attr(f"repeating_proficiencies_{rid}_name", wp)
        add_attr(f"repeating_proficiencies_{rid}_options-flag", "0")

    for tl in tools_list:
        rid = gen_r20_id()
        dex_mod = int((breakdown.get("dex") or {}).get("mod", 0))
        tl_bonus = dex_mod + pb
        add_attr(f"repeating_tool_{rid}_options-flag", "0")
        add_attr(f"repeating_tool_{rid}_toolname", tl)
        add_attr(f"repeating_tool_{rid}_toolattr", "DEXTERITY")
        add_attr(f"repeating_tool_{rid}_toolattr_base", "@{dexterity_mod}")
        add_attr(f"repeating_tool_{rid}_toolbonus", tl_bonus)
        add_attr(f"repeating_tool_{rid}_toolbonus_display", tl_bonus)
        add_attr(
            f"repeating_tool_{rid}_toolroll",
            "@{wtype}&{template:simple} {{rname=@{toolname}}} {{mod=@{toolbonus}}} {{r1=[[@{d20}+@{toolbonus}[Mods]@{pbd_safe}]]}} @{advantagetoggle}+@{toolbonus}[Mods]@{pbd_safe}]]}} {{global=@{global_skill_mod}}} @{charname_output}",
        )

    # --- 6. Coins, Inventory & Weapon Attacks ---
    coins = char.get("coins") or {}
    for ck in ("cp", "sp", "ep", "gp", "pp"):
        add_attr(ck, str(coins.get(ck, 0)))
    add_attr("weighttotal", float(sh.get("totalWeight") or 0))
    add_attr("encumberance", " ")

    attack_reporder: list[str] = []
    masteries_lookup = compendium.get("weaponMasteries") or {}
    active_masteries = [m.lower() for m in (sh.get("activeMasteries") or [])]

    has_dueling = any((af.get("feat") or {}).get("name") == "Dueling" for af in (sh.get("activeFeats") or []))
    has_archery = any((af.get("feat") or {}).get("name") == "Archery" for af in (sh.get("activeFeats") or []))
    has_pact_blade = any((ao.get("opt") or {}).get("id") == "pact of the blade|xphb" for ao in (sh.get("activeOptionalFeatures") or []))

    raw_inv_list = sh.get("inventory") or []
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

    melee_equipped_cnt = sum(
        1 for i in inv_list if i.get("equipped") and (i.get("item") or {}).get("isWeapon") and not (i.get("item") or {}).get("isRanged")
    )

    for inv in inv_list:
        item = inv.get("item") or {}
        if not item:
            continue
        inv_id = gen_r20_id()
        qty = int(inv.get("qty") or 1)
        equipped = bool(inv.get("equipped"))
        item_desc = entries_to_plain_paragraphs(item.get("entries") or [])

        # Append Weapon Mastery explanation if weapon has mastery
        w_masteries = item.get("mastery") or []
        if w_masteries and w_masteries[0] in masteries_lookup:
            m_name = w_masteries[0]
            m_desc = entries_to_plain_paragraphs(masteries_lookup[m_name].get("entries") or [])
            item_desc = f"{item_desc}\n\nMastery ({m_name}): {m_desc}".strip()

        add_attr(f"repeating_inventory_{inv_id}_itemname", item.get("name", "Item"))
        add_attr(f"repeating_inventory_{inv_id}_itemcount", str(qty))
        add_attr(f"repeating_inventory_{inv_id}_itemweight", str(item.get("weight") or 0))
        add_attr(f"repeating_inventory_{inv_id}_itemcontent", item_desc)
        add_attr(f"repeating_inventory_{inv_id}_equipped", "1" if equipped else "0")
        add_attr(f"repeating_inventory_{inv_id}_inventorysubflag", "0")
        add_attr(f"repeating_inventory_{inv_id}_useasresource", 0)

        # Create linked Roll20 Attack Row if equipped weapon
        if equipped and item.get("isWeapon"):
            atk_id = gen_r20_id()
            attack_reporder.append(atk_id)
            add_attr(f"repeating_inventory_{inv_id}_hasattack", 1)
            add_attr(f"repeating_inventory_{inv_id}_itemattackid", atk_id)

            props = item.get("properties") or []
            is_finesse = "Finesse" in props
            is_ranged = bool(item.get("isRanged"))

            str_mod = int((breakdown.get("str") or {}).get("mod", 0))
            dex_mod = int((breakdown.get("dex") or {}).get("mod", 0))
            cha_mod = int((breakdown.get("cha") or {}).get("mod", 0))

            ab_short = "dex" if (is_ranged or (is_finesse and dex_mod > str_mod)) else "str"
            if not is_ranged and has_pact_blade and cha_mod > int((breakdown.get(ab_short) or {}).get("mod", 0)):
                ab_short = "cha"

            ab_full_map = {"str": "strength", "dex": "dexterity", "cha": "charisma"}
            ab_tag_map = {"str": "STR", "dex": "DEX", "cha": "CHA"}
            ab_mod_val = int((breakdown.get(ab_short) or {}).get("mod", 0))
            ab_attr_ref = f"@{{{ab_full_map[ab_short]}_mod}}"
            ab_tag = ab_tag_map[ab_short]

            magic_b = int(item.get("bonusWeapon") or 0)
            to_hit = ab_mod_val + pb + magic_b + (2 if (is_ranged and has_archery) else 0)
            dmg_mod_extra = magic_b + (2 if (has_dueling and not is_ranged and "Two-Handed" not in props and melee_equipped_cnt == 1) else 0)
            total_dmg_bonus = ab_mod_val + dmg_mod_extra

            dmg_dice = item.get("dmg1") or "1d4"
            dmg_type = item.get("dmgType") or "Slashing"
            rng_str = item.get("range") or "5 ft."

            atk_desc_parts = []
            if props:
                atk_desc_parts.append(", ".join(props))
            if w_masteries:
                m_n = w_masteries[0]
                is_unlocked = any(m_n.lower() == x or item.get("name", "").lower() == x for x in active_masteries)
                if is_unlocked and m_n in masteries_lookup:
                    m_d = entries_to_plain_paragraphs(masteries_lookup[m_n].get("entries") or [])
                    atk_desc_parts.append(f"{m_n}: {m_d}")
            atk_desc_txt = "\n\n".join(atk_desc_parts)

            dmg_bonus_disp = f"+{total_dmg_bonus}" if total_dmg_bonus > 0 else (f"{total_dmg_bonus}" if total_dmg_bonus < 0 else "")
            mod_part_dmg = f" + {dmg_mod_extra}[MOD]" if dmg_mod_extra else ""
            magic_part_hit = f" + {magic_b}[MAGIC]" if magic_b else ""
            arch_part_hit = " + 2[ARCHERY]" if (is_ranged and has_archery) else ""

            add_attr(f"repeating_attack_{atk_id}_options-flag", "0")
            add_attr(f"repeating_attack_{atk_id}_itemid", inv_id)
            add_attr(f"repeating_attack_{atk_id}_atkname", item.get("name", "Weapon"))
            add_attr(f"repeating_attack_{atk_id}_atkflag", "{{attack=1}}")
            add_attr(f"repeating_attack_{atk_id}_atkattr_base", ab_attr_ref)
            add_attr(f"repeating_attack_{atk_id}_atkprofflag", "(@{pb})")
            add_attr(f"repeating_attack_{atk_id}_atkmagic", str(magic_b) if magic_b else "")
            add_attr(f"repeating_attack_{atk_id}_atkrange", rng_str)
            add_attr(f"repeating_attack_{atk_id}_atkbonus", f"+{to_hit}" if to_hit >= 0 else str(to_hit))
            add_attr(f"repeating_attack_{atk_id}_dmgflag", "{{damage=1}} {{dmg1flag=1}}")
            add_attr(f"repeating_attack_{atk_id}_dmgbase", dmg_dice)
            add_attr(f"repeating_attack_{atk_id}_dmgattr", ab_attr_ref)
            add_attr(f"repeating_attack_{atk_id}_dmgmod", str(dmg_mod_extra) if dmg_mod_extra else "")
            add_attr(f"repeating_attack_{atk_id}_dmgtype", dmg_type)
            add_attr(f"repeating_attack_{atk_id}_dmg2flag", 0)
            add_attr(f"repeating_attack_{atk_id}_dmg2base", "")
            add_attr(f"repeating_attack_{atk_id}_dmg2attr", "0")
            add_attr(f"repeating_attack_{atk_id}_dmg2type", "")
            add_attr(f"repeating_attack_{atk_id}_saveflag", "0")
            add_attr(f"repeating_attack_{atk_id}_atk_desc", atk_desc_txt)
            add_attr(f"repeating_attack_{atk_id}_atkdmgtype", f"{dmg_dice}{dmg_bonus_disp} {dmg_type} ")
            add_attr(
                f"repeating_attack_{atk_id}_rollbase_dmg",
                f"@{{wtype}}&{{template:dmg}} {{{{rname=@{{atkname}}}}}} @{{atkflag}} {{{{range=@{{atkrange}}}}}} @{{dmgflag}} {{{{dmg1=[[{dmg_dice} + {ab_mod_val}[{ab_tag}]{mod_part_dmg}]]}}}} {{{{dmg1type={dmg_type}}}}} @{{dmg2flag}} {{{{dmg2=[[0]]}}}} {{{{dmg2type=}}}} @{{saveflag}} {{{{desc=@{{atk_desc}}}}}} @{{hldmg}} {{{{spelllevel=@{{spelllevel}}}}}} {{{{innate=@{{spell_innate}}}}}} {{{{globaldamage=[[0]]}}}} {{{{globaldamagetype=@{{global_damage_mod_type}}}}}} @{{charname_output}}",
            )
            add_attr(
                f"repeating_attack_{atk_id}_rollbase_crit",
                f"@{{wtype}}&{{template:dmg}} {{{{crit=1}}}} {{{{rname=@{{atkname}}}}}} @{{atkflag}} {{{{range=@{{atkrange}}}}}} @{{dmgflag}} {{{{dmg1=[[{dmg_dice} + {ab_mod_val}[{ab_tag}]{mod_part_dmg}]]}}}} {{{{dmg1type={dmg_type}}}}} @{{dmg2flag}} {{{{dmg2=[[0]]}}}} {{{{dmg2type=}}}} {{{{crit1=[[{dmg_dice}]]}}}} {{{{crit2=[[0]]}}}} @{{saveflag}} {{{{desc=@{{atk_desc}}}}}} @{{hldmg}} {{{{spelllevel=@{{spelllevel}}}}}} {{{{innate=@{{spell_innate}}}}}} {{{{globaldamage=[[0]]}}}} {{{{globaldamagecrit=[[0]]}}}} {{{{globaldamagetype=@{{global_damage_mod_type}}}}}} @{{charname_output}}",
            )
            add_attr(
                f"repeating_attack_{atk_id}_rollbase",
                f"@{{wtype}}&{{template:atkdmg}} {{{{mod=@{{atkbonus}}}}}} {{{{rname=@{{atkname}}}}}} {{{{r1=[[@{{d20}}cs>@{{atkcritrange}} + {ab_mod_val}[{ab_tag}] + {pb}[PROF]{magic_part_hit}{arch_part_hit}]]}}}} @{{rtype}}cs>@{{atkcritrange}} + {ab_mod_val}[{ab_tag}] + {pb}[PROF]{magic_part_hit}{arch_part_hit}]]}}}} @{{atkflag}} {{{{range=@{{atkrange}}}}}} @{{dmgflag}} {{{{dmg1=[[{dmg_dice} + {ab_mod_val}[{ab_tag}]{mod_part_dmg}]]}}}} {{{{dmg1type={dmg_type}}}}} @{{dmg2flag}} {{{{dmg2=[[0]]}}}} {{{{dmg2type=}}}} {{{{crit1=[[{dmg_dice}[CRIT]]]}}}} {{{{crit2=[[0[CRIT]]]}}}} @{{saveflag}} {{{{desc=@{{atk_desc}}}}}} @{{hldmg}} {{{{spelllevel=@{{spelllevel}}}}}} {{{{innate=@{{spell_innate}}}}}} {{{{globalattack=@{{global_attack_mod}}}}}} {{{{globaldamage=[[0]]}}}} {{{{globaldamagecrit=[[0]]}}}} {{{{globaldamagetype=@{{global_damage_mod_type}}}}}} ammo=@{{ammo}} @{{charname_output}}",
            )

    # --- 7. Traits, Species Features, Feats, Invocations & Class Features (Strictly Deduplicated) ---
    traits_reporder: list[str] = []
    traits_by_norm_name: dict[str, str] = {}  # norm_name -> row_id

    def add_trait(name: str, desc: str, source: str = "Class", source_type: str = "") -> None:
        clean_name = name.strip()
        if not clean_name:
            return
        clean_desc = desc.strip() or clean_name
        norm_key = clean_name.lower()

        if norm_key in traits_by_norm_name:
            existing_tid = traits_by_norm_name[norm_key]
            desc_attr_name = f"repeating_traits_{existing_tid}_description"
            prev_desc = str(attribs[attr_index_by_name[desc_attr_name]]["current"])
            # Skip if identical or already contained; append only if genuinely distinct tier text
            if clean_desc == prev_desc or clean_desc in prev_desc:
                return
            if prev_desc in clean_desc:
                attribs[attr_index_by_name[desc_attr_name]]["current"] = clean_desc
                return
            attribs[attr_index_by_name[desc_attr_name]]["current"] = f"{prev_desc}\n\n{clean_desc}"
            return

        tid = unique_r20_id()
        traits_reporder.append(tid)
        traits_by_norm_name[norm_key] = tid
        add_attr(f"repeating_traits_{tid}_name", clean_name)
        add_attr(f"repeating_traits_{tid}_source", source)
        add_attr(f"repeating_traits_{tid}_source_type", source_type)
        add_attr(f"repeating_traits_{tid}_description", clean_desc)
        add_attr(f"repeating_traits_{tid}_options-flag", "0")
        add_attr(f"repeating_traits_{tid}_display_flag", "on")

    # Species Traits (only synthesize Darkvision if species entries don't already define it)
    species_entries = species_obj.get("entries") or []
    has_explicit_darkvision_entry = any(
        isinstance(ent, dict) and "darkvision" in str(ent.get("name") or "").lower()
        for ent in species_entries
    )
    if species_obj.get("darkvision") and not has_explicit_darkvision_entry:
        add_trait(
            "Darkvision",
            f"You have Darkvision with a range of {species_obj['darkvision']} feet.",
            "Race",
            species_name,
        )
    for ent in species_entries:
        if isinstance(ent, dict) and ent.get("name"):
            add_trait(ent["name"], entries_to_plain_paragraphs(ent.get("entries") or []), "Race", species_name)

    # Background marker
    if bg_obj.get("name"):
        add_trait(
            f"Background: {bg_obj['name']}",
            entries_to_plain_paragraphs(bg_obj.get("entries") or []),
            "Background",
            bg_obj["name"],
        )

    # Active Feats & Fighting Styles
    for af in sh.get("activeFeats") or []:
        f_obj = af.get("feat") or {}
        if f_obj.get("name"):
            add_trait(
                f_obj["name"],
                entries_to_plain_paragraphs(f_obj.get("entries") or []),
                "Feat",
                af.get("sourceLabel", "Feat"),
            )

    # Active Class Orders (Divine Order / Primal Order / Blessed Strikes / Elemental Fury)
    chosen_orders = char.get("classSpecialChoices") or {}
    for ord_def in (sh.get("specialMeta") or {}).get("orders") or []:
        val = chosen_orders.get(ord_def.get("key"))
        if val:
            opt_m = next((x for x in ord_def.get("options", []) if x.get("id") == val), None)
            if opt_m:
                add_trait(f"{ord_def.get('title', '')}: {opt_m['name']}", opt_m.get("desc", ""), "Class", cls_name)

    # Active Optional Features (Warlock Invocations, Metamagic, Battle Master Maneuvers, Arcane Shots)
    for ao in sh.get("activeOptionalFeatures") or []:
        opt_obj = ao.get("opt") or {}
        if opt_obj.get("name"):
            add_trait(
                opt_obj["name"],
                entries_to_plain_paragraphs(opt_obj.get("entries") or []),
                "Class",
                ao.get("groupTitle", cls_name),
            )

    # Class & Subclass Features (Lv 1..Current, skipping empty/redundant placeholders)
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
        add_trait(
            cf_name,
            cf_desc,
            "Class",
            f"{cf.get('origin', cls_name)} (Lv. {cf.get('level', 1)})",
        )

    if traits_reporder:
        add_attr("_reporder_repeating_traits", ",".join(traits_reporder))

    # --- 8. Spellcasting, Slots & Repeating Spells (with Roll20 Spellcards & Attacks) ---
    sc = sh.get("spellcasting")
    sp_ab_key = (sc or {}).get("ability") or "cha"
    sp_ab_full_map = {
        "str": "strength",
        "dex": "dexterity",
        "con": "constitution",
        "int": "intelligence",
        "wis": "wisdom",
        "cha": "charisma",
    }
    sp_ab_full = sp_ab_full_map.get(sp_ab_key, "charisma")
    sp_ab_attr = f"@{{{sp_ab_full}_mod}}+"
    sp_save_dc = int((sc or {}).get("saveDc") or (8 + pb + int((breakdown.get(sp_ab_key) or {}).get("mod", 0))))
    sp_atk_num = int(str((sc or {}).get("attackBonus") or "0").replace("+", ""))

    add_attr("caster_level", lvl if sc else 0)
    add_attr("spellcasting_ability", sp_ab_attr)
    add_attr("spell_attack_bonus", sp_atk_num)
    add_attr("spell_save_dc", sp_save_dc)
    add_attr("spell_attack_mod", 0)

    # Spell Slots 1..9 (supports both Standard Slots and Warlock Pact Magic Slots!)
    slots_9 = [0] * 9
    if sc:
        if sc.get("pact"):
            p_lvl = int(sc["pact"].get("level") or 1)
            p_cnt = int(sc["pact"].get("slots") or 1)
            if 1 <= p_lvl <= 9:
                slots_9[p_lvl - 1] = p_cnt
        elif sc.get("slots"):
            for idx, cnt in enumerate(sc["slots"][:9]):
                slots_9[idx] = int(cnt or 0)

    for s_idx in range(9):
        s_num = s_idx + 1
        cnt = slots_9[s_idx]
        add_attr(f"lvl{s_num}_slots_total", cnt)
        add_attr(f"lvl{s_num}_slots_expended", str(cnt))

    # Gather all Spells (Class Cantrips + Class Prepared + Nested Granted Spells, strictly deduplicated by ID & Name!)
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

    for sp, innate_label in spells_to_export:
        sp_lvl = int(sp.get("level") or 0)
        sec = "cantrip" if sp_lvl == 0 else str(sp_lvl)
        sp_row_id = gen_r20_id()

        comp_str = sp.get("components") or ""
        has_v = "V" in comp_str
        has_s = "S" in comp_str
        has_m = "M" in comp_str
        mat_match = re.search(r"M\s*\(([^)]+)\)", comp_str)
        mat_txt = mat_match.group(1) if mat_match else ""

        plain_desc = entries_to_plain_paragraphs(sp.get("entries") or [])
        hl_desc = entries_to_plain_paragraphs(sp.get("entriesHigherLevel") or [])
        school_low = (sp.get("school") or "evocation").lower()
        atk_kind, save_ab, sp_dmg_dice, sp_dmg_type = extract_spell_damage_and_save(sp, plain_desc)

        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellname", sp.get("name", "Spell"))
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellschool", school_low)
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spelllevel", "cantrip" if sp_lvl == 0 else str(sp_lvl))
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellcastingtime", sp.get("time", "1 Action"))
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellrange", sp.get("range", "Self"))
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellcomp_v", "{{v=1}}" if has_v else "0")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellcomp_s", "{{s=1}}" if has_s else "0")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellcomp_m", "{{m=1}}" if has_m else "0")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellcomp_materials", mat_txt)
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellconcentration", "{{concentration=1}}" if sp.get("concentration") else "")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellritual", "{{ritual=1}}" if sp.get("ritual") else "")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellduration", sp.get("duration", "Instantaneous"))
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spelldescription", plain_desc)
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellathigherlevels", hl_desc)
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_spell_ability", "spell")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_roll_output_dc", sp_save_dc)
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_innate", innate_label)
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_options-flag", "0")
        add_attr(f"repeating_spell-{sec}_{sp_row_id}_details-flag", "0")
        if sp_lvl > 0:
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellprepared", "1")

        # If damaging/attack spell, also create a linked Roll20 Attack Row just like Roll20's sheetworker!
        if sp_dmg_dice or atk_kind:
            sp_atk_id = gen_r20_id()
            attack_reporder.append(sp_atk_id)
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spelloutput", "ATTACK")
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellattackid", sp_atk_id)
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellattack", atk_kind or "None")
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spelldamage", sp_dmg_dice)
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spelldamagetype", sp_dmg_type)
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spellsave", save_ab)
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_includedesc", "on")
            add_attr(
                f"repeating_spell-{sec}_{sp_row_id}_rollcontent",
                f"%{{{char_old_id}|repeating_attack_{sp_atk_id}_attack}}",
            )

            is_atk_roll = bool(atk_kind)
            is_save_roll = bool(save_ab) and not is_atk_roll
            atk_bonus_disp = (f"+{sp_atk_num}" if sp_atk_num >= 0 else str(sp_atk_num)) if is_atk_roll else (f"DC{sp_save_dc}" if is_save_roll else "-")
            full_sp_desc = f"{plain_desc}\n\nAt Higher Levels: {hl_desc}".strip() if hl_desc else plain_desc

            add_attr(f"repeating_attack_{sp_atk_id}_options-flag", "0")
            add_attr(f"repeating_attack_{sp_atk_id}_spellid", sp_row_id)
            add_attr(f"repeating_attack_{sp_atk_id}_spelllevel", "cantrip" if sp_lvl == 0 else str(sp_lvl))
            add_attr(f"repeating_attack_{sp_atk_id}_atkname", sp.get("name", "Spell"))
            add_attr(f"repeating_attack_{sp_atk_id}_atkattr_base", "spell")
            add_attr(f"repeating_attack_{sp_atk_id}_savedc", "(@{spell_save_dc})")
            add_attr(f"repeating_attack_{sp_atk_id}_atkflag", "{{attack=1}}" if is_atk_roll else "0")
            add_attr(f"repeating_attack_{sp_atk_id}_dmgflag", "{{damage=1}} {{dmg1flag=1}}" if sp_dmg_dice else "0")
            add_attr(f"repeating_attack_{sp_atk_id}_dmgbase", sp_dmg_dice)
            add_attr(f"repeating_attack_{sp_atk_id}_dmgattr", "0")
            add_attr(f"repeating_attack_{sp_atk_id}_dmgtype", sp_dmg_type)
            add_attr(f"repeating_attack_{sp_atk_id}_dmg2flag", 0)
            add_attr(f"repeating_attack_{sp_atk_id}_dmg2base", "")
            add_attr(f"repeating_attack_{sp_atk_id}_dmg2attr", "0")
            add_attr(f"repeating_attack_{sp_atk_id}_dmg2type", "")
            add_attr(f"repeating_attack_{sp_atk_id}_atkrange", sp.get("range", ""))
            add_attr(
                f"repeating_attack_{sp_atk_id}_saveflag",
                "{{save=1}} {{saveattr=@{saveattr}}} {{savedesc=@{saveeffect}}} {{savedc=[[[[@{savedc}]][SAVE]]]}}" if is_save_roll else "0",
            )
            add_attr(f"repeating_attack_{sp_atk_id}_saveattr", save_ab)
            add_attr(f"repeating_attack_{sp_atk_id}_saveeffect", "")
            add_attr(f"repeating_attack_{sp_atk_id}_spell_innate", innate_label)
            add_attr(f"repeating_attack_{sp_atk_id}_atk_desc", full_sp_desc)
            add_attr(
                f"repeating_attack_{sp_atk_id}_spelldesc_link",
                f"%{{{char_old_id}|repeating_spell-{sec}_{sp_row_id}_output}}",
            )
            add_attr(f"repeating_attack_{sp_atk_id}_atkdmgtype", f"{sp_dmg_dice} {sp_dmg_type} ".strip() + " ")
            add_attr(f"repeating_attack_{sp_atk_id}_atkbonus", atk_bonus_disp)

            r1_expr = f"[[@{{d20}}cs>20 + {sp_atk_num}[SPELL]]]" if is_atk_roll else "[[0d20cs>20]]"
            r2_part = f"@{{rtype}}cs>20 + {sp_atk_num}[SPELL]]]}}}}" if is_atk_roll else "{{r2=[[0d20cs>20]]}}"
            dmg_expr = sp_dmg_dice or "0"

            add_attr(
                f"repeating_attack_{sp_atk_id}_rollbase_dmg",
                f"@{{wtype}}&{{template:dmg}} {{{{rname=@{{atkname}}}}}} @{{atkflag}} {{{{range=@{{atkrange}}}}}} @{{dmgflag}} {{{{dmg1=[[{dmg_expr}]]}}}} {{{{dmg1type={sp_dmg_type}}}}} @{{dmg2flag}} {{{{dmg2=[[0]]}}}} {{{{dmg2type=}}}} @{{saveflag}} {{{{desc=@{{atk_desc}}}}}} @{{hldmg}} {{{{spelllevel=@{{spelllevel}}}}}} {{{{innate=@{{spell_innate}}}}}} {{{{globaldamage=[[0]]}}}} {{{{globaldamagetype=@{{global_damage_mod_type}}}}}} {{{{spelldesc_link=[Show Spell Description](~repeating_attack_spelldesc_link)}}}} @{{charname_output}}",
            )
            add_attr(
                f"repeating_attack_{sp_atk_id}_rollbase_crit",
                f"@{{wtype}}&{{template:dmg}} {{{{crit=1}}}} {{{{rname=@{{atkname}}}}}} @{{atkflag}} {{{{range=@{{atkrange}}}}}} @{{dmgflag}} {{{{dmg1=[[{dmg_expr}]]}}}} {{{{dmg1type={sp_dmg_type}}}}} @{{dmg2flag}} {{{{dmg2=[[0]]}}}} {{{{dmg2type=}}}} {{{{crit1=[[{dmg_expr}]]}}}} {{{{crit2=[[0]]}}}} @{{saveflag}} {{{{desc=@{{atk_desc}}}}}} @{{hldmg}} {{{{spelllevel=@{{spelllevel}}}}}} {{{{innate=@{{spell_innate}}}}}} {{{{globaldamage=[[0]]}}}} {{{{globaldamagecrit=[[0]]}}}} {{{{globaldamagetype=@{{global_damage_mod_type}}}}}} {{{{spelldesc_link=[Show Spell Description](~repeating_attack_spelldesc_link)}}}} @{{charname_output}}",
            )
            add_attr(
                f"repeating_attack_{sp_atk_id}_rollbase",
                f"@{{wtype}}&{{template:atkdmg}} {{{{mod=@{{atkbonus}}}}}} {{{{rname=@{{atkname}}}}}} {{{{r1={r1_expr}}}}} {r2_part} @{{atkflag}} {{{{range=@{{atkrange}}}}}} @{{dmgflag}} {{{{dmg1=[[{dmg_expr}]]}}}} {{{{dmg1type={sp_dmg_type}}}}} @{{dmg2flag}} {{{{dmg2=[[0]]}}}} {{{{dmg2type=}}}} {{{{crit1=[[{dmg_expr}[CRIT]]]}}}} {{{{crit2=[[0[CRIT]]]}}}} @{{saveflag}} {{{{desc=@{{atk_desc}}}}}} @{{hldmg}} {{{{spelllevel=@{{spelllevel}}}}}} {{{{innate=@{{spell_innate}}}}}} {{{{globalattack=@{{global_attack_mod}}}}}} {{{{globaldamage=[[0]]}}}} {{{{globaldamagecrit=[[0]]}}}} {{{{globaldamagetype=@{{global_damage_mod_type}}}}}} ammo=@{{ammo}} {{{{spelldesc_link=[Show Spell Description](~repeating_attack_spelldesc_link)}}}} @{{charname_output}}",
            )
        else:
            lvl_query = (
                "0"
                if sp_lvl == 0
                else f"?{{Cast at what level? @{{spelllevel}}|{'|'.join(f'Level {n},{n}' for n in range(sp_lvl, 10))}}}"
            )
            add_attr(f"repeating_spell-{sec}_{sp_row_id}_spelloutput", "SPELLCARD")
            add_attr(
                f"repeating_spell-{sec}_{sp_row_id}_rollcontent",
                f"@{{wtype}}&{{template:spell}} {{{{level=@{{spellschool}} {lvl_query}}}}} {{{{name=@{{spellname}}}}}} {{{{castingtime=@{{spellcastingtime}}}}}} {{{{range=@{{spellrange}}}}}} {{{{target=@{{spelltarget}}}}}} @{{spellcomp_v}} @{{spellcomp_s}} @{{spellcomp_m}} {{{{material=@{{spellcomp_materials}}}}}} {{{{duration=@{{spellduration}}}}}} {{{{description=@{{spelldescription}}}}}} {{{{athigherlevels=@{{spellathigherlevels}}}}}} @{{spellritual}} {{{{innate=@{{innate}}}}}} {{{{savedc=@{{spell_save_dc}}}}}} @{{spellconcentration}} @{{charname_output}}",
            )

    if attack_reporder:
        add_attr("_reporder_repeating_attack", ",".join(attack_reporder))

    # --- 9. Personality, Class Resources & Biographical Attributes ---
    det = char.get("details") or {}
    add_attr("personality_traits", det.get("personality") or "")
    add_attr("ideals", det.get("ideals") or "")
    add_attr("bonds", det.get("bonds") or "")
    add_attr("flaws", det.get("flaws") or "")
    add_attr("allies_and_organizations", det.get("allies") or "")
    add_attr("treasure", det.get("treasure") or "")
    add_attr("options-flag-personality", "0")
    add_attr("options-flag-ideals", "0")
    add_attr("options-flag-bonds", "0")
    add_attr("options-flag-flaws", "0")
    add_attr("hero_points", 0)
    add_attr("mobile_navigation_toggle", "0")
    add_attr("mobile_segment_switch", "features")
    add_attr("drop_category", "")
    add_attr("drop_name", "")
    add_attr("drop_data", "")
    add_attr("drop_content", "")

    # Class Resource (matches Roll20 sheet class_resource & bar2_link)
    cha_mod = int((breakdown.get("cha") or {}).get("mod", 0))
    wis_mod = int((breakdown.get("wis") or {}).get("mod", 0))
    class_res_map: dict[str, tuple[str, int]] = {
        "Barbarian": ("Rage", 2 if lvl < 3 else (3 if lvl < 6 else (4 if lvl < 12 else (5 if lvl < 17 else 6)))),
        "Bard": ("Bardic Inspiration", max(1, cha_mod)),
        "Cleric": ("Channel Divinity", 2 if lvl < 6 else (3 if lvl < 18 else 4)),
        "Druid": ("Wild Shape", 2 if lvl < 6 else (3 if lvl < 17 else 4)),
        "Fighter": ("Second Wind", 2 if lvl < 4 else (3 if lvl < 10 else 4)),
        "Monk": ("Focus Points", lvl if lvl >= 2 else 0),
        "Paladin": ("Lay on Hands", lvl * 5),
        "Ranger": ("Favored Enemy", 2 if lvl < 5 else (3 if lvl < 9 else (4 if lvl < 13 else (5 if lvl < 17 else 6)))),
        "Sorcerer": ("Sorcery Points", lvl if lvl >= 2 else 0),
        "Warlock": ("Magical Cunning / Pact", 1 if lvl >= 2 else pb),
        "Wizard": ("Arcane Recovery", 1),
        "Artificer": ("Flash of Genius", max(1, int((breakdown.get("int") or {}).get("mod", 0))) if lvl >= 7 else pb),
    }
    res_name, res_max = class_res_map.get(cls_name, ("Heroic Inspiration", 1))
    add_attr("class_resource_name", res_name)
    class_res_id = add_attr("class_resource", str(res_max), str(res_max))
    add_attr("other_resource_name", "Heroic Inspiration")
    add_attr("other_resource", "1", "1")

    # --- 10. Default Token & Token Action Abilities (Exact match to Selene Nox) ---
    default_token_obj = {
        "imgsrc": "",
        "width": 70,
        "height": 70,
        "name": char_name,
        "show_tooltip": False,
        "controlledby": "all",
        "represents": char_old_id,
        "bar1_value": str(max_hp),
        "bar1_max": str(max_hp),
        "bar1_link": hp_attr_id,
        "bar2_value": str(res_max),
        "bar2_max": str(res_max),
        "bar2_link": class_res_id,
        "showname": True,
        "dim_light_opacity": "0.75",
    }

    abilities_macros = [
        {
            "name": "Attack 1",
            "description": "",
            "istokenaction": True,
            "action": "%{selected|repeating_attack_$0_attack}",
            "order": -1,
        },
        {
            "name": "Attack 2",
            "description": "",
            "istokenaction": True,
            "action": "%{selected|repeating_attack_$1_attack}",
            "order": -1,
        },
        {
            "name": "Attack 3",
            "description": "",
            "istokenaction": True,
            "action": "%{selected|repeating_attack_$2_attack}",
            "order": -1,
        },
        {
            "name": "Tool 1",
            "description": "",
            "istokenaction": True,
            "action": "%{selected|repeating_tool_$0_tool}",
            "order": -1,
        },
        {
            "name": "Whisper GM",
            "description": "",
            "istokenaction": True,
            "action": "/w gm ?{Message to whisper the GM?}",
            "order": -1,
        },
        {
            "name": "Favorite Spells",
            "description": "",
            "istokenaction": True,
            "action": "/w @{character_name} &{template:npcaction} {{rname=Favorite Spells}} {{description=Favorite Spells are the first spells in each level of your spellbook.\n\r[Cantrip](~selected|repeating_spell-cantrip_$0_spell)\n[1st Level](~selected|repeating_spell-1_$0_spell)\n\r[2nd Level](~selected|repeating_spell-2_$0_spell)\n\r[3rd Level](~selected|repeating_spell-3_$0_spell)\n\r[4th Level](~selected|repeating_spell-4_$0_spell)\n\r[5th Level](~selected|repeating_spell-5_$0_spell)}}",
            "order": -1,
        },
        {
            "name": "Dual Attack",
            "description": "",
            "istokenaction": False,
            "action": "%{selected|repeating_attack_$0_attack}\n\r%{selected|repeating_attack_$0_attack}",
            "order": -1,
        },
        {
            "name": "Saves",
            "description": "",
            "istokenaction": True,
            "action": "@{selected|wtype}&{template:simple} @{selected|rtype}?{Save|Strength, +@{selected|strength_save_bonus}@{selected|pbd_safe}]]&#125;&#125; {{rname=Strength Save&#125;&#125 {{mod=@{selected|strength_save_bonus}&#125;&#125; {{r1=[[@{selected|d20}+@{selected|strength_save_bonus}@{selected|pbd_safe}]]&#125;&#125; |Dexterity, +@{selected|dexterity_save_bonus}@{selected|pbd_safe}]]&#125;&#125; {{rname=Dexterity Save&#125;&#125 {{mod=@{selected|dexterity_save_bonus}&#125;&#125; {{r1=[[@{selected|d20}+@{selected|dexterity_save_bonus}@{selected|pbd_safe}]]&#125;&#125; |Constitution, +@{selected|constitution_save_bonus}@{selected|pbd_safe}]]&#125;&#125; {{rname=Constitution Save&#125;&#125 {{mod=@{selected|constitution_save_bonus}&#125;&#125; {{r1=[[@{selected|d20}+@{selected|constitution_save_bonus}@{selected|pbd_safe}]]&#125;&#125; |Intelligence, +@{selected|intelligence_save_bonus}@{selected|pbd_safe}]]&#125;&#125; {{rname=Intelligence Save&#125;&#125 {{mod=@{selected|intelligence_save_bonus}&#125;&#125; {{r1=[[@{selected|d20}+@{selected|intelligence_save_bonus}@{selected|pbd_safe}]]&#125;&#125; |Wisdom, +@{selected|wisdom_save_bonus}@{selected|pbd_safe}]]&#125;&#125; {{rname=Wisdom Save&#125;&#125 {{mod=@{selected|wisdom_save_bonus}&#125;&#125; {{r1=[[@{selected|d20}+@{selected|wisdom_save_bonus}@{selected|pbd_safe}]]&#125;&#125; |Charisma, +@{selected|charisma_save_bonus}@{selected|pbd_safe}]]&#125;&#125; {{rname=Charisma Save&#125;&#125 {{mod=@{selected|charisma_save_bonus}&#125;&#125; {{r1=[[@{selected|d20}+@{selected|charisma_save_bonus}@{selected|pbd_safe}]]&#125;&#125;}@{selected|global_save_mod}@{selected|charname_output}",
            "order": -1,
        },
        {
            "name": "Skill-Check",
            "description": "",
            "istokenaction": True,
            "action": "@{selected|wtype}&{template:simple} @{selected|rtype}?{Ability|Acrobatics, +@{selected|acrobatics_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Acrobatics&#125;&#125; {{mod=@{selected|acrobatics_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|acrobatics_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Animal Handling, +@{selected|animal_handling_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Animal Handling&#125;&#125; {{mod=@{selected|animal_handling_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|animal_handling_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Arcana, +@{selected|arcana_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Arcana&#125;&#125; {{mod=@{selected|arcana_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|arcana_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Athletics, +@{selected|athletics_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Athletics&#125;&#125; {{mod=@{selected|athletics_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|athletics_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Deception, +@{selected|deception_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Deception&#125;&#125; {{mod=@{selected|deception_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|deception_bonus}@{selected|pbd_safe} ]]&#125;&#125; |History, +@{selected|history_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=History&#125;&#125; {{mod=@{selected|history_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|history_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Insight, +@{selected|insight_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Insight&#125;&#125; {{mod=@{selected|insight_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|insight_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Intimidation, +@{selected|intimidation_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Intimidation&#125;&#125; {{mod=@{selected|intimidation_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|intimidation_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Investigation, +@{selected|investigation_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Investigation&#125;&#125; {{mod=@{selected|investigation_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|investigation_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Medicine, +@{selected|medicine_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Medicine&#125;&#125; {{mod=@{selected|medicine_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|medicine_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Nature, +@{selected|nature_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Nature&#125;&#125; {{mod=@{selected|nature_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|nature_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Perception, +@{selected|perception_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Perception&#125;&#125; {{mod=@{selected|perception_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|perception_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Performance, +@{selected|performance_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Performance&#125;&#125; {{mod=@{selected|performance_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|performance_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Persuasion, +@{selected|persuasion_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Persuasion&#125;&#125; {{mod=@{selected|persuasion_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|persuasion_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Religion, +@{selected|religion_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Religion&#125;&#125; {{mod=@{selected|religion_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|religion_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Sleight of Hand, +@{selected|sleight_of_hand_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Sleight of Hand&#125;&#125; {{mod=@{selected|sleight_of_hand_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|sleight_of_hand_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Stealth, +@{selected|stealth_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Stealth&#125;&#125; {{mod=@{selected|stealth_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|stealth_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Survival, +@{selected|survival_bonus}@{selected|pbd_safe} ]]&#125;&#125; {{rname=Survival&#125;&#125; {{mod=@{selected|survival_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|survival_bonus}@{selected|pbd_safe} ]]&#125;&#125; |Strength, +@{selected|strength_mod}@{selected|jack_attr}[STR]]]&#125;&#125; {{rname=Strength&#125;&#125; {{mod=@{selected|strength_mod}@{selected|jack_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|strength_mod}@{selected|jack_attr}[STR]]]&#125;&#125; |Dexterity, +@{selected|dexterity_mod}@{selected|jack_attr}[DEX]]]&#125;&#125; {{rname=Dexterity&#125;&#125; {{mod=@{selected|dexterity_mod}@{selected|jack_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|dexterity_mod}@{selected|jack_attr}[DEX]]]&#125;&#125; |Constitution, +@{selected|constitution_mod}@{selected|jack_attr}[CON]]]&#125;&#125; {{rname=Constitution&#125;&#125; {{mod=@{selected|constitution_mod}@{selected|jack_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|constitution_mod}@{selected|jack_attr}[CON]]]&#125;&#125; |Intelligence, +@{selected|intelligence_mod}@{selected|jack_attr}[INT]]]&#125;&#125; {{rname=Intelligence&#125;&#125; {{mod=@{selected|intelligence_mod}@{selected|jack_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|intelligence_mod}@{selected|jack_attr}[INT]]]&#125;&#125; |Wisdom, +@{selected|wisdom_mod}@{selected|jack_attr}[WIS]]]&#125;&#125; {{rname=Wisdom&#125;&#125; {{mod=@{selected|wisdom_mod}@{selected|jack_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|wisdom_mod}@{selected|jack_attr}[WIS]]]&#125;&#125; |Charisma, +@{selected|charisma_mod}@{selected|jack_attr}[CHA]]]&#125;&#125; {{rname=Charisma&#125;&#125; {{mod=@{selected|charisma_mod}@{selected|jack_bonus}&#125;&#125; {{r1=[[ @{selected|d20} + @{selected|charisma_mod}@{selected|jack_attr}[CHA]]]&#125;&#125; } @{selected|global_skill_mod} @{selected|charname_output}",
            "order": -1,
        },
        {
            "name": "Initiative",
            "description": "",
            "istokenaction": True,
            "action": "%{selected|npc_init}",
            "order": -1,
        },
    ]

    return {
        "schema_version": 3,
        "type": "character",
        "character": {
            "oldId": char_old_id,
            "name": char_name,
            "avatar": "",
            "bio": det.get("backstory") or "",
            "gmnotes": det.get("notes") or "",
            "defaulttoken": json.dumps(default_token_obj, ensure_ascii=False, separators=(",", ":")),
            "tags": "[]",
            "controlledby": "all",
            "inplayerjournals": "all",
            "attribs": attribs,
            "abilities": abilities_macros,
        },
    }
