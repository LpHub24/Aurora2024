"""
Multi-page D&D 5.5e / 2024 PDF Character Sheet Generator (Aurora Style).
Uses ReportLab + Pillow to produce tabletop-ready character sheets with portrait,
stats, skills, weapon masteries, features, inventory, and spell sheets.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from scripts.sync_5etools import strip_5e_tags

CRIMSON = colors.HexColor("#9E2028")
DARK_SLATE = colors.HexColor("#171C28")
GOLD_ACCENT = colors.HexColor("#B8892D")
BORDER_GRAY = colors.HexColor("#C8CDD8")
BG_SOFT = colors.HexColor("#F4F5F8")
BG_WARM = colors.HexColor("#FBF8F1")
TEXT_DARK = colors.HexColor("#181B22")
TEXT_MUTED = colors.HexColor("#555E70")


def flatten_entries_text(entries: Any, max_chars: int = 900) -> str:
    """
    Convert nested 5e.tools entries into safe ReportLab XML markup.
    Truncates strictly on raw character count BEFORE wrapping tags so <b>...</b>
    blocks are never left unclosed and all special XML chars (&, <, >) are escaped.
    """
    segments: list[tuple[str, str]] = []  # (kind: 'bold' | 'text', plain_str)

    def walk(node: Any) -> None:
        if not node:
            return
        if isinstance(node, str):
            cleaned = strip_5e_tags(node).strip()
            if cleaned:
                segments.append(("text", cleaned))
        elif isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            nm = node.get("name")
            if nm:
                clean_nm = strip_5e_tags(str(nm)).strip()
                if clean_nm:
                    segments.append(("bold", f"{clean_nm}."))
            if "entry" in node:
                walk(node["entry"])
            if "entries" in node:
                walk(node["entries"])
            if "items" in node:
                walk(node["items"])

    walk(entries)

    out_parts: list[str] = []
    used_chars = 0
    truncated = False

    for kind, plain in segments:
        sep_len = 1 if out_parts else 0
        rem = max_chars - used_chars - sep_len
        if rem <= 0:
            truncated = True
            break
        if len(plain) > rem:
            cut = plain[:rem].rsplit(" ", 1)[0].strip() if " " in plain[:rem] else plain[:rem].strip()
            if cut:
                escaped_cut = xml_escape(cut + "...")
                out_parts.append(f"<b>{escaped_cut}</b>" if kind == "bold" else escaped_cut)
            elif out_parts:
                out_parts[-1] = out_parts[-1] + "..."
            truncated = True
            break
        escaped = xml_escape(plain)
        out_parts.append(f"<b>{escaped}</b>" if kind == "bold" else escaped)
        used_chars += sep_len + len(plain)

    if truncated and out_parts and not out_parts[-1].endswith("...") and not out_parts[-1].endswith("...</b>"):
        out_parts[-1] = out_parts[-1] + "..."

    return " ".join(out_parts).strip()


def xml_escape(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def resolve_portrait_image(
    portrait_url: str,
    images_dirs: dict[str, Path] | None = None,
    aurora_portraits_dir: Path | None = None,
    local_portraits_dir: Path | None = None,
    size_px: tuple[int, int] = (240, 240),
) -> io.BytesIO | None:
    if not portrait_url:
        return None
    clean = unquote(portrait_url)
    marker = "/api/portraits/file/"
    target_path: Path | None = None
    if marker in clean:
        rest = clean.split(marker, 1)[1]
        if "/" in rest:
            src, fname = rest.split("/", 1)
            base: Path | None = None
            if images_dirs and src in images_dirs:
                base = images_dirs[src]
            elif src == "custom" and local_portraits_dir:
                base = local_portraits_dir
            elif aurora_portraits_dir:
                base = aurora_portraits_dir
            if base is not None:
                candidate = (base / fname).resolve()
                if str(candidate).startswith(str(base.resolve())) and candidate.is_file():
                    target_path = candidate
    if not target_path:
        return None

    try:
        with PILImage.open(target_path) as im:
            im = im.convert("RGB")
            im.thumbnail(size_px)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=90)
            buf.seek(0)
            return buf
    except Exception:
        return None


def fmt_mod(val: int) -> str:
    return f"+{val}" if val >= 0 else str(val)


def generate_character_pdf(
    payload: dict[str, Any],
    compendium: dict[str, Any],
    images_dirs: dict[str, Path] | None = None,
    aurora_portraits_dir: Path | None = None,
    local_portraits_dir: Path | None = None,
) -> bytes:
    char = payload.get("character", {})
    sh = payload.get("computed", {})

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.42 * inch,
        bottomMargin=0.42 * inch,
        title=f"{char.get('name', 'Personaje')} - D&D 2024",
    )

    styles = getSampleStyleSheet()
    st_title = ParagraphStyle(
        "CharTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=19,
        leading=22,
        textColor=CRIMSON,
        spaceAfter=2,
    )
    st_sub = ParagraphStyle(
        "CharSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=12.5,
        textColor=TEXT_MUTED,
    )
    st_sec = ParagraphStyle(
        "SecHeader",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=CRIMSON,
        spaceBefore=8,
        spaceAfter=4,
    )
    st_body = ParagraphStyle(
        "BodySmall",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=TEXT_DARK,
        spaceAfter=4,
    )
    st_cell = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10.2,
        textColor=TEXT_DARK,
    )

    story: list[Any] = []

    # --- PAGE 1: MAIN CHARACTER SHEET ---
    sp_name = (sh.get("species") or {}).get("name", "")
    lineage = f" ({char.get('speciesLineage')})" if char.get("speciesLineage") else ""
    cls_name = (sh.get("cls") or {}).get("name", "")
    sub_name = f" — {(sh.get('subclass') or {}).get('name')}" if sh.get("subclass") else ""
    bg_name = (sh.get("background") or {}).get("name", "")
    lvl = sh.get("level", 1)

    seen_langs: set[str] = set()
    dedup_langs: list[str] = []
    for lg in char.get("languages") or ["Common"]:
        if isinstance(lg, str) and lg.strip() and lg.strip().lower() not in seen_langs:
            seen_langs.add(lg.strip().lower())
            dedup_langs.append(lg.strip())

    header_text = [
        Paragraph(xml_escape(char.get("name") or "Aventurero"), st_title),
        Paragraph(
            f"<b>Nivel {lvl}</b> · {xml_escape(sp_name + lineage)} · <b>{xml_escape(cls_name + sub_name)}</b>",
            st_sub,
        ),
        Paragraph(
            f"Trasfondo: <b>{xml_escape(bg_name)}</b> · Alineamiento: {xml_escape(char.get('alignment', ''))} · "
            f"Jugador: {xml_escape(char.get('playerName') or '—')}",
            st_sub,
        ),
        Paragraph(
            f"Idiomas: {xml_escape(', '.join(dedup_langs or ['Common']))}",
            st_sub,
        ),
    ]

    p_img_buf = resolve_portrait_image(
        char.get("portraitUrl", ""),
        images_dirs=images_dirs,
        aurora_portraits_dir=aurora_portraits_dir,
        local_portraits_dir=local_portraits_dir,
    )
    if p_img_buf:
        img_flow = Image(p_img_buf, width=0.92 * inch, height=0.92 * inch)
        banner_tbl = Table([[img_flow, header_text]], colWidths=[1.05 * inch, 6.55 * inch])
    else:
        banner_tbl = Table([[header_text]], colWidths=[7.6 * inch])

    banner_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), BG_WARM),
                ("BOX", (0, 0), (-1, -1), 1.2, GOLD_ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 7))

    # Combat KPI Strip
    kpis = [
        ("CLASE ARMADURA", str(sh.get("ac", 10))),
        ("PUNTOS DE GOLPE", str(sh.get("maxHp", 10))),
        ("DADO DE GOLPE", f"{lvl}d{sh.get('hd', 8)}"),
        ("INICIATIVA", fmt_mod(int(sh.get("initiative", 0)))),
        ("VELOCIDAD", f"{sh.get('speed', 30)} ft"),
        ("COMPETENCIA", f"+{sh.get('profBonus', 2)}"),
        ("PERC. PASIVA", str(sh.get("passivePerception", 10))),
    ]
    kpi_row_vals = [
        Paragraph(f"<para align='center'><font size='13'><b>{v}</b></font><br/><font size='6.5' color='#555E70'>{lbl}</font></para>", st_cell)
        for lbl, v in kpis
    ]
    kpi_tbl = Table([kpi_row_vals], colWidths=[7.6 * inch / 7.0] * 7)
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.7, BORDER_GRAY),
                ("BACKGROUND", (0, 0), (-1, -1), BG_SOFT),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(kpi_tbl)
    story.append(Spacer(1, 7))

    # 6 Ability Scores Row
    ab_order = [
        ("str", "FUERZA"),
        ("dex", "DESTREZA"),
        ("con", "CONSTITUCIÓN"),
        ("int", "INTELIGENCIA"),
        ("wis", "SABIDURÍA"),
        ("cha", "CARISMA"),
    ]
    ab_cells = []
    breakdown = sh.get("breakdown", {})
    saves = sh.get("savingThrows", {})
    for k, label in ab_order:
        bd = breakdown.get(k, {"total": 10, "mod": 0})
        sv = saves.get(k, {"proficient": False, "total": 0})
        dot = "●" if sv.get("proficient") else "○"
        ab_cells.append(
            Paragraph(
                f"<para align='center'><font size='7' color='#555E70'><b>{label}</b></font><br/>"
                f"<font size='14' color='#9E2028'><b>{fmt_mod(int(bd.get('mod', 0)))}</b></font> "
                f"<font size='10'>({bd.get('total', 10)})</font><br/>"
                f"<font size='7.5'>{dot} Salv: <b>{fmt_mod(int(sv.get('total', 0)))}</b></font></para>",
                st_cell,
            )
        )
    ab_tbl = Table([ab_cells], colWidths=[7.6 * inch / 6.0] * 6)
    ab_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.8, GOLD_ACCENT),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(ab_tbl)
    story.append(Spacer(1, 8))

    # Two-Column Middle Layout: Left = 18 Skills, Right = Attacks + Active Feats + Coins/Inventory
    skills_map = sh.get("skills", {})
    skill_rows = [[Paragraph("<b>HABILIDAD</b>", st_cell), Paragraph("<para align='right'><b>BONO</b></para>", st_cell)]]
    for sk_key in sorted(skills_map.keys(), key=lambda x: skills_map[x].get("name", x)):
        s_obj = skills_map[sk_key]
        marker = "◆" if s_obj.get("expertise") else ("●" if s_obj.get("proficient") else "○")
        skill_rows.append(
            [
                Paragraph(
                    f"{marker} {xml_escape(s_obj.get('name', sk_key))} <font color='#6e7891'>({s_obj.get('ability', '').upper()})</font>",
                    st_cell,
                ),
                Paragraph(f"<para align='right'><b>{fmt_mod(int(s_obj.get('total', 0)))}</b></para>", st_cell),
            ]
        )
    skills_tbl = Table(skill_rows, colWidths=[1.95 * inch, 0.55 * inch])
    skills_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), DARK_SLATE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    right_col_flow: list[Any] = []
    right_col_flow.append(Paragraph("ATAQUES Y MAESTRÍAS DE ARMAS (2024)", st_sec))

    attacks = []
    seen_atks: set[tuple[str, str, str]] = set()
    for a in sh.get("attacks", []):
        akey = (
            str(a.get("name", "")).strip().lower(),
            str(a.get("toHit", "")),
            str(a.get("damage", "")),
        )
        if akey not in seen_atks:
            seen_atks.add(akey)
            attacks.append(a)

    if attacks:
        atk_rows = [
            [
                Paragraph("<font color='white'><b>Arma</b></font>", st_cell),
                Paragraph("<font color='white'><b>Ataque</b></font>", st_cell),
                Paragraph("<font color='white'><b>Daño</b></font>", st_cell),
                Paragraph("<font color='white'><b>Maestría 2024</b></font>", st_cell),
            ]
        ]
        for a in attacks:
            m_txt = a.get("mastery") or "—"
            if a.get("masteryUnlocked") and a.get("mastery"):
                m_txt = f"{m_txt} (Activa)"
            atk_rows.append(
                [
                    Paragraph(f"<b>{xml_escape(a.get('name', ''))}</b>", st_cell),
                    Paragraph(f"<b>{xml_escape(a.get('toHit', ''))}</b>", st_cell),
                    Paragraph(xml_escape(a.get("damage", "")), st_cell),
                    Paragraph(xml_escape(m_txt), st_cell),
                ]
            )
        atk_tbl = Table(atk_rows, colWidths=[1.65 * inch, 0.65 * inch, 1.45 * inch, 1.15 * inch])
        atk_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), CRIMSON),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        right_col_flow.append(atk_tbl)
    else:
        right_col_flow.append(Paragraph("Sin armas equipadas actualmente.", st_body))

    # Weapon Mastery Descriptions if character has active masteries
    active_mast_names = list(dict.fromkeys(sh.get("activeMasteries") or []))
    if active_mast_names:
        items_by_name = {
            str(it.get("name", "")).lower(): it
            for it in (compendium.get("items") or [])
            if it.get("isWeapon") and it.get("mastery")
        }
        wm_labels = []
        for wm_n in active_mast_names:
            it_m = items_by_name.get(wm_n.lower())
            prop_n = (it_m.get("mastery") or [""])[0] if it_m else ""
            wm_labels.append(f"{wm_n} ({prop_n})" if prop_n else wm_n)
        right_col_flow.append(
            Paragraph(
                f"<b>Armas con Maestría Dominada:</b> {xml_escape(', '.join(wm_labels))}",
                st_body,
            )
        )

    right_col_flow.append(Paragraph("DOTES ACTIVAS (FEATS)", st_sec))
    seen_pdf_feats: set[str] = set()
    for af in sh.get("activeFeats", []):
        feat_obj = af.get("feat", {})
        fname = str(feat_obj.get("name", "")).strip()
        if not fname:
            continue
        is_rep_feat = bool(feat_obj.get("repeatable")) or fname.lower().startswith("elemental adept")
        if not is_rep_feat and fname.lower() in seen_pdf_feats:
            continue
        seen_pdf_feats.add(fname.lower())
        right_col_flow.append(
            Paragraph(
                f"<b>{xml_escape(fname)}</b> <i>({xml_escape(af.get('sourceLabel', ''))})</i>: "
                f"{flatten_entries_text(feat_obj.get('entries', []), 260)}",
                st_body,
            )
        )

    right_col_flow.append(Paragraph("EQUIPO Y RIQUEZA", st_sec))
    coins = char.get("coins", {})
    coin_str = " · ".join(f"{coins.get(k, 0)} {k.upper()}" for k in ["pp", "gp", "ep", "sp", "cp"])
    right_col_flow.append(Paragraph(f"<b>Monedas:</b> {coin_str}", st_body))

    inv_items = sh.get("inventory", [])
    if inv_items:
        merged_pdf_inv: dict[tuple[str, bool, bool], dict[str, Any]] = {}
        for i in inv_items:
            iname = (i.get("item") or {}).get("name", "")
            if not iname:
                continue
            ik = (iname.lower(), bool(i.get("equipped")), bool(i.get("attuned")))
            if ik in merged_pdf_inv:
                merged_pdf_inv[ik]["qty"] += int(i.get("qty", 1))
            else:
                merged_pdf_inv[ik] = {
                    "name": iname,
                    "qty": int(i.get("qty", 1)),
                    "equipped": bool(i.get("equipped")),
                    "attuned": bool(i.get("attuned")),
                }
        inv_txt = ", ".join(
            f"{v['qty']}x {xml_escape(v['name'])}"
            + (" [E]" if v["equipped"] else "")
            + (" [S]" if v["attuned"] else "")
            for v in merged_pdf_inv.values()
        )
        right_col_flow.append(Paragraph(inv_txt, st_body))

    main_grid = Table([[skills_tbl, right_col_flow]], colWidths=[2.62 * inch, 4.98 * inch])
    main_grid.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(main_grid)

    # --- PAGE 2: FEATURES, SPECIES TRAITS & BIOGRAPHY ---
    story.append(PageBreak())
    story.append(Paragraph(f"RASGOS Y CAPACIDADES — {xml_escape(char.get('name', ''))}", st_title))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD_ACCENT, spaceAfter=8))

    if sh.get("species"):
        sp_obj = sh["species"]
        story.append(Paragraph(f"RASGOS DE ESPECIE: {xml_escape(sp_obj.get('name', '').upper())}", st_sec))
        story.append(Paragraph(flatten_entries_text(sp_obj.get("entries", []), 1400), st_body))

    active_opts = sh.get("activeOptionalFeatures") or []
    special_orders = (sh.get("specialMeta") or {}).get("orders") or []
    chosen_orders = char.get("classSpecialChoices") or {}
    if active_opts or any(chosen_orders.get(o.get("key")) for o in special_orders):
        story.append(Paragraph("OPCIONES ESPECIALES DE CLASE (INVOCACIONES / METAMAGIA / MANIOBRAS / ÓRDENES)", st_sec))
        for ord_def in special_orders:
            val = chosen_orders.get(ord_def.get("key"))
            if val:
                opt_match = next((x for x in ord_def.get("options", []) if x.get("id") == val), None)
                if opt_match:
                    story.append(
                        Paragraph(
                            f"<b>{xml_escape(opt_match['name'])}</b> <i>({xml_escape(ord_def.get('title', ''))})</i>: "
                            f"{xml_escape(opt_match.get('desc', ''))}",
                            st_body,
                        )
                    )
        seen_pdf_opts: set[str] = set()
        for ao in active_opts:
            opt_obj = ao.get("opt") or {}
            oname = str(opt_obj.get("name", "")).strip()
            if not oname or oname.lower() in seen_pdf_opts:
                continue
            seen_pdf_opts.add(oname.lower())
            story.append(
                KeepTogether(
                    [
                        Paragraph(
                            f"<b>{xml_escape(oname)}</b> "
                            f"<font color='#555E70'>({xml_escape(ao.get('groupTitle', ''))})</font>: "
                            f"{flatten_entries_text(opt_obj.get('entries', []), 600)}",
                            st_body,
                        )
                    ]
                )
            )

    story.append(Paragraph(f"RASGOS DE CLASE Y SUBCLASE (NIVELES 1–{lvl})", st_sec))
    skip_pdf_cls_placeholders = {
        "ability score improvement",
        "epic boon",
        "subclass feature",
        "eldritch invocation options",
        "metamagic options",
        "maneuver options",
        "arcane shot options",
        f"{cls_name.lower()} subclass",
    }
    seen_pdf_cls_feats: dict[str, str] = {}
    for feat_entry in sh.get("unlockedFeatures", []):
        fn = str(feat_entry.get("name", "")).strip()
        fn_low = fn.lower()
        if not fn or fn_low in skip_pdf_cls_placeholders:
            continue
        rendered_body = flatten_entries_text(feat_entry.get("entries", []), 700)
        if fn_low in seen_pdf_cls_feats and seen_pdf_cls_feats[fn_low] == rendered_body:
            continue
        seen_pdf_cls_feats[fn_low] = rendered_body
        story.append(
            KeepTogether(
                [
                    Paragraph(
                        f"<b>Nivel {feat_entry.get('level')} — {xml_escape(fn)}</b> "
                        f"<font color='#555E70'>({xml_escape(feat_entry.get('origin', ''))})</font>: "
                        f"{rendered_body}",
                        st_body,
                    )
                ]
            )
        )

    det = char.get("details") or {}
    if any(det.get(k) for k in ("personality", "ideals", "bonds", "flaws", "backstory")):
        story.append(Paragraph("PERSONALIDAD E HISTORIA", st_sec))
        for label, key in [
            ("Personalidad", "personality"),
            ("Ideales", "ideals"),
            ("Vínculos", "bonds"),
            ("Defectos", "flaws"),
            ("Historia", "backstory"),
        ]:
            if det.get(key):
                story.append(Paragraph(f"<b>{label}:</b> {xml_escape(det[key])}", st_body))

    # --- PAGE 3: SPELLCASTING SHEET (IF APPLICABLE) ---
    chosen_ids = list(char.get("selectedCantripIds") or []) + list(char.get("preparedSpellIds") or [])
    granted_spells = sh.get("grantedSpells") or []
    sc = sh.get("spellcasting")
    if sc or chosen_ids or granted_spells:
        story.append(PageBreak())
        story.append(Paragraph(f"HOJA DE CONJUROS 2024 — {xml_escape(char.get('name', ''))}", st_title))
        story.append(HRFlowable(width="100%", thickness=1, color=CRIMSON, spaceAfter=6))

        if sc:
            slots_txt = ""
            if sc.get("pact"):
                p = sc["pact"]
                slots_txt = f"Magia del Pacto: {p.get('slots')} espacios de Nivel {p.get('level')}"
            elif sc.get("slots"):
                slots_txt = " · ".join(
                    f"Nv.{idx + 1}: {'O ' * cnt}({cnt})"
                    for idx, cnt in enumerate(sc["slots"])
                    if cnt > 0
                )
            story.append(
                Paragraph(
                    f"<b>Característica Mágica:</b> {xml_escape(sc.get('abilityShort', ''))} · "
                    f"<b>CD Salvación de Conjuros:</b> {sc.get('saveDc')} · "
                    f"<b>Bono de Ataque de Conjuro:</b> {sc.get('attackBonus')}<br/>"
                    f"<b>Espacios de Conjuro:</b> {slots_txt or '—'}",
                    st_body,
                )
            )
            story.append(Spacer(1, 6))

        sp_lookup = {s["id"]: s for s in compendium.get("spells", [])}
        spells_by_key: dict[str, list[Any]] = {}

        for gs in granted_spells:
            sp_obj = gs.get("spell") or {}
            sp_name = str(sp_obj.get("name") or "").strip()
            if not sp_name:
                continue
            dedup_k = (sp_obj.get("id") or sp_name).strip().lower()
            src_lbl = str(gs.get("sourceLabel") or "").strip()
            if dedup_k in spells_by_key:
                existing_lbl = spells_by_key[dedup_k][1]
                if src_lbl and src_lbl not in existing_lbl:
                    spells_by_key[dedup_k][1] = f"{existing_lbl} · {src_lbl}" if existing_lbl else src_lbl
            else:
                spells_by_key[dedup_k] = [sp_obj, src_lbl]

        for sid in chosen_ids:
            if sid in sp_lookup:
                sp_obj = sp_lookup[sid]
                dedup_k = (sp_obj.get("id") or sp_obj.get("name") or "").strip().lower()
                if dedup_k and dedup_k not in spells_by_key:
                    spells_by_key[dedup_k] = [sp_obj, ""]

        combined_entries: list[tuple[dict[str, Any], str]] = [
            (pair[0], pair[1]) for pair in spells_by_key.values()
        ]
        combined_entries.sort(key=lambda pair: (pair[0].get("level", 0), pair[0].get("name", "")))

        if combined_entries:
            sp_rows = [
                [
                    Paragraph("<font color='white'><b>Nv.</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Conjuro</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Tiempo / Alcance</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Duración / Resumen</b></font>", st_cell),
                ]
            ]
            for s, origin_tag in combined_entries:
                lv_lbl = "Truco" if s["level"] == 0 else f"Nv. {s['level']}"
                flags = (" [C]" if s.get("concentration") else "") + (" [R]" if s.get("ritual") else "")
                origin_html = f"<br/><font size='6.8' color='#9E2028'>[{xml_escape(origin_tag)}]</font>" if origin_tag else ""
                sp_rows.append(
                    [
                        Paragraph(f"<b>{lv_lbl}</b>", st_cell),
                        Paragraph(f"<b>{xml_escape(s['name'])}</b>{flags}{origin_html}<br/><font size='7' color='#555E70'>{xml_escape(s.get('school', ''))}</font>", st_cell),
                        Paragraph(f"{xml_escape(s.get('time', ''))}<br/>{xml_escape(s.get('range', ''))}", st_cell),
                        Paragraph(f"<i>{xml_escape(s.get('duration', ''))}</i> — {flatten_entries_text(s.get('entries', []), 230)}", st_cell),
                    ]
                )
            sp_tbl = Table(sp_rows, colWidths=[0.55 * inch, 1.55 * inch, 1.35 * inch, 4.15 * inch], repeatRows=1)
            sp_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), DARK_SLATE),
                        ("GRID", (0, 0), (-1, -1), 0.45, BORDER_GRAY),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(sp_tbl)

    doc.build(story)
    return buf.getvalue()
