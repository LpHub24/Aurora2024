"""
Multi-page Unabridged D&D 5e (2024 / 2014 / Homebrew) PDF Character Sheet Generator.
Uses ReportLab + Pillow to produce complete, tabletop-ready character sheets where
every trait, feat, weapon mastery, class/subclass feature, optional feature, magic item,
biographical detail, and spell description is rendered in FULL without truncation.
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


def xml_escape(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def clean_5e_xml(text: Any) -> str:
    """Strips 5e.tools {@tag ...} syntax into clean human-readable text and escapes XML entities."""
    cleaned = strip_5e_tags(str(text or "")).strip()
    return xml_escape(cleaned)


def entries_to_flowables(
    entries: Any,
    st_body: ParagraphStyle,
    st_bullet: ParagraphStyle,
    st_subhead: ParagraphStyle,
    st_cell: ParagraphStyle,
    max_width: float = 7.6 * inch,
) -> list[Any]:
    """
    Recursively converts nested 5e.tools `entries` (paragraphs, sub-sections, lists,
    named items, insets/quotes, and tables) into splittable ReportLab flowables
    with ZERO character truncation.
    """
    flowables: list[Any] = []

    def render_cell_plain(cell: Any) -> str:
        if cell is None:
            return ""
        if isinstance(cell, (str, int, float)):
            return clean_5e_xml(cell)
        if isinstance(cell, list):
            return "<br/>".join(x for x in (render_cell_plain(c) for c in cell) if x)
        if isinstance(cell, dict):
            if "roll" in cell and isinstance(cell["roll"], dict):
                r = cell["roll"]
                if "exact" in r:
                    return xml_escape(str(r["exact"]))
                return xml_escape(f"{r.get('min', '')}–{r.get('max', '')}")
            parts: list[str] = []
            if cell.get("name"):
                parts.append(f"<b>{clean_5e_xml(cell['name'])}.</b>")
            if "entry" in cell:
                parts.append(render_cell_plain(cell["entry"]))
            if "entries" in cell:
                parts.append(render_cell_plain(cell["entries"]))
            if "items" in cell:
                parts.append(render_cell_plain(cell["items"]))
            return " ".join(p for p in parts if p)
        return clean_5e_xml(str(cell))

    def walk(node: Any, depth: int = 0) -> None:
        if not node:
            return
        if isinstance(node, str):
            txt = clean_5e_xml(node)
            if txt:
                for line in txt.split("\n"):
                    line_s = line.strip()
                    if line_s:
                        flowables.append(Paragraph(line_s, st_body))
            return

        if isinstance(node, list):
            for item in node:
                walk(item, depth)
            return

        if not isinstance(node, dict):
            txt = clean_5e_xml(str(node))
            if txt:
                flowables.append(Paragraph(txt, st_body))
            return

        ntype = node.get("type", "entries")

        if ntype in ("entries", "section", "inset", "insetReadaloud", "quote", "options"):
            nm = clean_5e_xml(node.get("name", ""))
            sub_entries = node.get("entries") or []
            # Inline lead-in bold title if first child is a plain string paragraph
            if nm and sub_entries and isinstance(sub_entries[0], str) and depth > 0:
                first_txt = clean_5e_xml(sub_entries[0])
                flowables.append(Paragraph(f"<b>{nm}.</b> {first_txt}", st_body))
                for rest in sub_entries[1:]:
                    walk(rest, depth + 1)
            else:
                if nm:
                    flowables.append(Paragraph(f"<b>{nm}</b>", st_subhead))
                walk(sub_entries, depth + 1)
            if node.get("by"):
                flowables.append(Paragraph(f"<i>— {clean_5e_xml(node['by'])}</i>", st_body))
            return

        if ntype in ("item", "itemSub"):
            nm = clean_5e_xml(node.get("name", ""))
            prefix = f"• <b>{nm}.</b> " if nm else "• "
            if "entry" in node and isinstance(node["entry"], str):
                flowables.append(Paragraph(f"{prefix}{clean_5e_xml(node['entry'])}", st_bullet))
            elif "entries" in node and isinstance(node["entries"], list) and node["entries"]:
                first = node["entries"][0]
                if isinstance(first, str):
                    flowables.append(Paragraph(f"{prefix}{clean_5e_xml(first)}", st_bullet))
                    for rest in node["entries"][1:]:
                        walk(rest, depth + 1)
                else:
                    if nm:
                        flowables.append(Paragraph(f"• <b>{nm}</b>", st_bullet))
                    walk(node["entries"], depth + 1)
            elif nm:
                flowables.append(Paragraph(f"• <b>{nm}</b>", st_bullet))
            return

        if ntype == "list":
            for it in node.get("items") or []:
                if isinstance(it, str):
                    txt = clean_5e_xml(it)
                    if txt:
                        flowables.append(Paragraph(f"• {txt}", st_bullet))
                else:
                    walk(it, depth + 1)
            return

        if ntype == "table":
            caption = clean_5e_xml(node.get("caption", ""))
            if caption:
                flowables.append(Paragraph(f"<b>{caption}</b>", st_subhead))
            col_labels = node.get("colLabels") or []
            raw_rows = node.get("rows") or []
            num_cols = max(
                len(col_labels),
                max(
                    (
                        len(r if isinstance(r, list) else (r.get("row") or []))
                        for r in raw_rows
                        if isinstance(r, (list, dict))
                    ),
                    default=0,
                ),
            )
            if num_cols <= 0:
                return

            tbl_rows: list[list[Any]] = []
            has_header = bool(col_labels)
            if has_header:
                padded_headers = list(col_labels) + [""] * (num_cols - len(col_labels))
                tbl_rows.append(
                    [Paragraph(f"<font color='white'><b>{clean_5e_xml(h)}</b></font>", st_cell) for h in padded_headers[:num_cols]]
                )

            for r in raw_rows:
                cells_src = r if isinstance(r, list) else (r.get("row") if isinstance(r, dict) else [])
                if not isinstance(cells_src, list):
                    continue
                padded = list(cells_src) + [""] * (num_cols - len(cells_src))
                tbl_rows.append([Paragraph(render_cell_plain(c), st_cell) for c in padded[:num_cols]])

            if tbl_rows:
                col_w = max_width / float(num_cols)
                t = Table(tbl_rows, colWidths=[col_w] * num_cols, repeatRows=1 if has_header else 0)
                t_styles = [
                    ("GRID", (0, 0), (-1, -1), 0.45, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
                if has_header:
                    t_styles.append(("BACKGROUND", (0, 0), (-1, 0), DARK_SLATE))
                t.setStyle(TableStyle(t_styles))
                flowables.append(Spacer(1, 2))
                flowables.append(t)
                flowables.append(Spacer(1, 4))
            return

        # Generic fallback for other 5e.tools dict structures
        if node.get("name"):
            flowables.append(Paragraph(f"<b>{clean_5e_xml(node['name'])}</b>", st_subhead))
        if "entry" in node:
            walk(node["entry"], depth + 1)
        if "entries" in node:
            walk(node["entries"], depth + 1)
        if "items" in node:
            walk(node["items"], depth + 1)

    walk(entries, 0)
    return flowables


def append_unabridged_block(
    story: list[Any],
    header_markup: str,
    entries: Any,
    st_item_title: ParagraphStyle,
    st_body: ParagraphStyle,
    st_bullet: ParagraphStyle,
    st_subhead: ParagraphStyle,
    st_cell: ParagraphStyle,
    extra_lead_paragraphs: list[Paragraph] | None = None,
) -> None:
    """
    Appends a titled rules block with ALL of its unabridged flowables.
    Keeps the title glued only to its first short paragraph so headings are never
    orphaned while arbitrarily long multi-page entries split smoothly with zero LayoutError.
    """
    header_p = Paragraph(header_markup, st_item_title)
    body_flows = list(extra_lead_paragraphs or []) + entries_to_flowables(
        entries, st_body, st_bullet, st_subhead, st_cell
    )
    if not body_flows:
        story.append(header_p)
        story.append(Spacer(1, 3))
        return

    first = body_flows[0]
    if isinstance(first, Paragraph) and len(first.text) < 800:
        story.append(KeepTogether([header_p, first]))
        story.extend(body_flows[1:])
    else:
        story.append(header_p)
        story.extend(body_flows)
    story.append(Spacer(1, 4))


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


def div_badge_txt(entity_or_div: Any) -> str:
    div = ""
    src = ""
    if isinstance(entity_or_div, dict):
        div = str(entity_or_div.get("division") or "")
        src = str(entity_or_div.get("source") or "")
    elif isinstance(entity_or_div, str):
        div = entity_or_div
    tag = "HB" if div == "homebrew" else ("2014" if div == "2014" else "2024")
    return f"[{tag} · {src}]" if src else f"[{tag}]"


def add_page_footer(canvas_obj: Any, doc_obj: Any) -> None:
    canvas_obj.saveState()
    canvas_obj.setFont("Helvetica", 7.5)
    canvas_obj.setFillColor(TEXT_MUTED)
    canvas_obj.drawString(0.45 * inch, 0.25 * inch, "Aurora 2024 — Hoja de Personaje Completa (2024 · 2014 · Homebrew)")
    canvas_obj.drawRightString(letter[0] - 0.45 * inch, 0.25 * inch, f"Página {doc_obj.page}")
    canvas_obj.restoreState()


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
        topMargin=0.40 * inch,
        bottomMargin=0.44 * inch,
        title=f"{char.get('name', 'Personaje')} - Hoja Completa Aurora",
    )

    styles = getSampleStyleSheet()
    st_title = ParagraphStyle(
        "CharTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=21,
        textColor=CRIMSON,
        spaceAfter=2,
    )
    st_sub = ParagraphStyle(
        "CharSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=TEXT_MUTED,
    )
    st_sec = ParagraphStyle(
        "SecHeader",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=CRIMSON,
        spaceBefore=9,
        spaceAfter=4,
    )
    st_item_title = ParagraphStyle(
        "ItemTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12.5,
        textColor=DARK_SLATE,
        backColor=BG_WARM,
        borderPadding=(3, 5, 3, 5),
        spaceBefore=5,
        spaceAfter=3,
    )
    st_subhead = ParagraphStyle(
        "SubHead",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.7,
        leading=11.2,
        textColor=CRIMSON,
        spaceBefore=3,
        spaceAfter=1.5,
    )
    st_body = ParagraphStyle(
        "BodyFull",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.4,
        textColor=TEXT_DARK,
        spaceAfter=3,
    )
    st_bullet = ParagraphStyle(
        "BulletFull",
        parent=st_body,
        leftIndent=11,
        spaceAfter=2.2,
    )
    st_cell = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.0,
        textColor=TEXT_DARK,
    )

    story: list[Any] = []

    # =========================================================================
    # PAGE 1: SUMMARY SHEET, COMBAT STATS, SKILLS, ATTACKS & INVENTORY
    # =========================================================================
    sp_obj = sh.get("species") or {}
    cls_obj = sh.get("cls") or {}
    sub_obj = sh.get("subclass") or {}
    bg_obj = sh.get("background") or {}

    sp_name = sp_obj.get("name", "")
    extra_sp_opts = [x for x in (char.get("speciesLineage"), char.get("speciesAncestry")) if x]
    lineage = f" ({', '.join(str(x) for x in extra_sp_opts)})" if extra_sp_opts else ""
    cls_name = cls_obj.get("name", "")
    sub_name = f" — {sub_obj.get('name')}" if sub_obj.get("name") else ""
    bg_name = bg_obj.get("name", "")
    lvl = int(sh.get("level", 1) or 1)

    seen_langs: set[str] = set()
    dedup_langs: list[str] = []
    for lg in char.get("languages") or ["Common"]:
        if isinstance(lg, str) and lg.strip() and lg.strip().lower() not in seen_langs:
            seen_langs.add(lg.strip().lower())
            dedup_langs.append(lg.strip())

    granted_tools = [str(t).strip() for t in (sh.get("grantedTools") or []) if str(t).strip()]

    header_text = [
        Paragraph(xml_escape(char.get("name") or "Aventurero"), st_title),
        Paragraph(
            f"<b>Nivel {lvl}</b> · {xml_escape(sp_name + lineage)} "
            f"<font size='7.5' color='#555E70'>{xml_escape(div_badge_txt(sp_obj)) if sp_name else ''}</font> · "
            f"<b>{xml_escape(cls_name + sub_name)}</b> "
            f"<font size='7.5' color='#555E70'>{xml_escape(div_badge_txt(cls_obj)) if cls_name else ''}</font>",
            st_sub,
        ),
        Paragraph(
            f"Trasfondo: <b>{xml_escape(bg_name or '—')}</b> · "
            f"Alineamiento: {xml_escape(char.get('alignment') or '—')} · "
            f"Deidad: {xml_escape(char.get('deity') or '—')} · "
            f"Jugador: {xml_escape(char.get('playerName') or '—')}",
            st_sub,
        ),
        Paragraph(
            f"Idiomas: {xml_escape(', '.join(dedup_langs or ['Common']))}"
            + (f" · Herramientas: {xml_escape(', '.join(granted_tools))}" if granted_tools else ""),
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
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 6))

    # Combat KPI Strip
    other_speeds_map = sp_obj.get("otherSpeeds") or {}
    other_spd_str = ", ".join(f"{k} {v} ft" for k, v in other_speeds_map.items())
    speed_val = f"{sh.get('speed', 30)} ft" + (f" ({other_spd_str})" if other_spd_str else "")
    kpis = [
        ("CLASE ARMADURA", str(sh.get("ac", 10))),
        ("PUNTOS DE GOLPE", str(sh.get("maxHp", 10))),
        ("DADO DE GOLPE", f"{lvl}d{sh.get('hd', 8)}"),
        ("INICIATIVA", fmt_mod(int(sh.get("initiative", 0)))),
        ("VELOCIDAD", speed_val),
        ("COMPETENCIA", f"+{sh.get('profBonus', 2)}"),
        ("PERC. PASIVA", str(sh.get("passivePerception", 10))),
    ]
    kpi_row_vals = [
        Paragraph(
            f"<para align='center'><font size='12'><b>{xml_escape(v)}</b></font><br/>"
            f"<font size='6.3' color='#555E70'>{lbl}</font></para>",
            st_cell,
        )
        for lbl, v in kpis
    ]
    kpi_tbl = Table([kpi_row_vals], colWidths=[7.6 * inch / 7.0] * 7)
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.7, BORDER_GRAY),
                ("BACKGROUND", (0, 0), (-1, -1), BG_SOFT),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ]
        )
    )
    story.append(kpi_tbl)
    if sh.get("acFormula"):
        story.append(
            Paragraph(
                f"<font size='7.5' color='#555E70'>Cálculo de CA activo: <b>{xml_escape(sh['acFormula'])}</b>"
                + (f" · Visión en la Oscuridad: <b>{sp_obj.get('darkvision')} ft</b>" if sp_obj.get("darkvision") else "")
                + "</font>",
                st_body,
            )
        )
    else:
        story.append(Spacer(1, 5))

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
                f"<font size='13.5' color='#9E2028'><b>{fmt_mod(int(bd.get('mod', 0)))}</b></font> "
                f"<font size='9.5'>({bd.get('total', 10)})</font><br/>"
                f"<font size='7.3'>{dot} Salv: <b>{fmt_mod(int(sv.get('total', 0)))}</b></font></para>",
                st_cell,
            )
        )
    ab_tbl = Table([ab_cells], colWidths=[7.6 * inch / 6.0] * 6)
    ab_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.8, GOLD_ACCENT),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ]
        )
    )
    story.append(ab_tbl)
    story.append(Spacer(1, 6))

    # Left Column: 18 Skills | Right Column: Attacks + Quick Active Index + Wealth/Inventory
    skills_map = sh.get("skills", {})
    skill_rows = [[Paragraph("<font color='white'><b>HABILIDAD</b></font>", st_cell), Paragraph("<para align='right'><font color='white'><b>BONO</b></font></para>", st_cell)]]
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
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("TOPPADDING", (0, 0), (-1, -1), 2.3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.3),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    right_col_flow: list[Any] = []
    right_col_flow.append(Paragraph("ATAQUES Y MAESTRÍAS DE ARMAS", st_sec))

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
                Paragraph("<font color='white'><b>Arma / Propiedades</b></font>", st_cell),
                Paragraph("<font color='white'><b>Ataque</b></font>", st_cell),
                Paragraph("<font color='white'><b>Daño</b></font>", st_cell),
                Paragraph("<font color='white'><b>Maestría</b></font>", st_cell),
            ]
        ]
        for a in attacks:
            m_txt = a.get("mastery") or "—"
            if a.get("masteryUnlocked") and a.get("mastery"):
                m_txt = f"{m_txt} (Activa)"
            props_sub = f"<br/><font size='6.6' color='#555E70'>{xml_escape(a.get('properties', ''))}</font>" if a.get("properties") else ""
            atk_rows.append(
                [
                    Paragraph(f"<b>{xml_escape(a.get('name', ''))}</b>{props_sub}", st_cell),
                    Paragraph(f"<b>{xml_escape(a.get('toHit', ''))}</b>", st_cell),
                    Paragraph(xml_escape(a.get("damage", "")), st_cell),
                    Paragraph(xml_escape(m_txt), st_cell),
                ]
            )
        atk_tbl = Table(atk_rows, colWidths=[1.80 * inch, 0.58 * inch, 1.37 * inch, 1.15 * inch])
        atk_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), CRIMSON),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        right_col_flow.append(atk_tbl)
    else:
        right_col_flow.append(Paragraph("Sin armas equipadas actualmente.", st_body))

    active_mast_names = list(dict.fromkeys(sh.get("activeMasteries") or []))
    items_by_name = {
        str(it.get("name", "")).lower(): it
        for it in (compendium.get("items") or [])
        if it.get("isWeapon") and it.get("mastery")
    }
    used_mastery_props: list[str] = []
    if active_mast_names:
        wm_labels = []
        for wm_n in active_mast_names:
            it_m = items_by_name.get(wm_n.lower())
            prop_n = (it_m.get("mastery") or [""])[0] if it_m else ""
            if prop_n and prop_n not in used_mastery_props:
                used_mastery_props.append(prop_n)
            wm_labels.append(f"{wm_n} ({prop_n})" if prop_n else wm_n)
        right_col_flow.append(
            Paragraph(
                f"<b>Maestrías Dominadas:</b> {xml_escape(', '.join(wm_labels))}",
                st_body,
            )
        )

    # Compact index of Active Feats & Special Options on Page 1 (full texts rendered on Page 2+ so Page 1 never overflows)
    dedup_active_feats: list[dict[str, Any]] = []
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
        dedup_active_feats.append(af)

    right_col_flow.append(Paragraph("RESUMEN DE DOTES Y OPCIONES ACTIVAS", st_sec))
    if dedup_active_feats:
        feat_summary_str = " · ".join(
            f"<b>{xml_escape(af['feat']['name'])}</b> <font color='#555E70'>({xml_escape(af.get('sourceLabel', ''))})</font>"
            for af in dedup_active_feats
        )
        right_col_flow.append(Paragraph(f"<b>Dotes:</b> {feat_summary_str}", st_body))
    else:
        right_col_flow.append(Paragraph("<b>Dotes:</b> Ninguna seleccionada.", st_body))

    active_opts = sh.get("activeOptionalFeatures") or []
    if active_opts:
        opts_summary = ", ".join(xml_escape((ao.get("opt") or {}).get("name", "")) for ao in active_opts if (ao.get("opt") or {}).get("name"))
        right_col_flow.append(Paragraph(f"<b>Opciones de Clase:</b> {opts_summary}", st_body))
    right_col_flow.append(
        Paragraph("<font size='7.3' color='#555E70'><i>* El texto completo e íntegro de todas las dotes, rasgos, objetos y conjuros se detalla a partir de la Página 2.</i></font>", st_body)
    )

    right_col_flow.append(Paragraph("EQUIPO, CARGA Y RIQUEZA", st_sec))
    coins = char.get("coins", {})
    coin_str = " · ".join(f"{coins.get(k, 0)} {k.upper()}" for k in ["pp", "gp", "ep", "sp", "cp"])
    right_col_flow.append(
        Paragraph(
            f"<b>Monedas:</b> {coin_str} · <b>Carga:</b> {sh.get('totalWeight', 0)} / {sh.get('carryCapacity', 150)} lb · "
            f"<b>Sintonización:</b> {sh.get('attunedCount', 0)}/3",
            st_body,
        )
    )

    inv_items = sh.get("inventory", [])
    merged_pdf_inv: dict[tuple[str, bool, bool], dict[str, Any]] = {}
    if inv_items:
        for i in inv_items:
            item_obj = i.get("item") or {}
            iname = item_obj.get("name", "")
            if not iname:
                continue
            ik = (iname.lower(), bool(i.get("equipped")), bool(i.get("attuned")))
            if ik in merged_pdf_inv:
                merged_pdf_inv[ik]["qty"] += int(i.get("qty", 1))
            else:
                merged_pdf_inv[ik] = {
                    "name": iname,
                    "item": item_obj,
                    "qty": int(i.get("qty", 1)),
                    "equipped": bool(i.get("equipped")),
                    "attuned": bool(i.get("attuned")),
                }
        inv_txt = ", ".join(
            f"{v['qty']}x {xml_escape(v['name'])}"
            + (" [Equipado]" if v["equipped"] else "")
            + (" [Sintonizado]" if v["attuned"] else "")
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

    # =========================================================================
    # PAGE 2+: COMPLETE UNABRIDGED RULES & FEATURES REFERENCE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph(f"RASGOS, DOTES Y CAPACIDADES COMPLETAS — {xml_escape(char.get('name', ''))}", st_title))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD_ACCENT, spaceAfter=6))

    # 1. Complete Weapon Mastery Property Rules (if any active)
    wm_dict = compendium.get("weaponMasteries") or {}
    if used_mastery_props:
        story.append(Paragraph("PROPIEDADES DE MAESTRÍA DE ARMAS DOMINADAS (TEXTO COMPLETO)", st_sec))
        for prop_name in used_mastery_props:
            wm_entry = wm_dict.get(prop_name)
            if wm_entry and wm_entry.get("entries"):
                matching_weaps = [
                    wm_n for wm_n in active_mast_names
                    if ((items_by_name.get(wm_n.lower()) or {}).get("mastery") or [""])[0] == prop_name
                ]
                weap_note = f" — Armas: {', '.join(matching_weaps)}" if matching_weaps else ""
                append_unabridged_block(
                    story,
                    f"<b>{xml_escape(prop_name)}</b> <font color='#555E70'>{xml_escape(weap_note)}</font>",
                    wm_entry.get("entries", []),
                    st_item_title,
                    st_body,
                    st_bullet,
                    st_subhead,
                    st_cell,
                )

    # 2. Complete Active Feats & Fighting Styles
    if dedup_active_feats:
        story.append(Paragraph("DOTES Y ESTILOS DE PELEA ACTIVOS (TEXTO COMPLETO)", st_sec))
        for af in dedup_active_feats:
            feat_obj = af["feat"]
            prereq = feat_obj.get("prerequisiteText")
            lead = []
            if prereq:
                lead.append(Paragraph(f"<i>Requisito: {xml_escape(prereq)}</i>", st_body))
            append_unabridged_block(
                story,
                f"<b>{xml_escape(feat_obj['name'])}</b> "
                f"<font color='#555E70'>({xml_escape(af.get('sourceLabel', ''))} · {xml_escape(div_badge_txt(feat_obj))})</font>",
                feat_obj.get("entries", []),
                st_item_title,
                st_body,
                st_bullet,
                st_subhead,
                st_cell,
                extra_lead_paragraphs=lead,
            )

    # 3. Complete Species Traits & Background Details
    if sp_obj and sp_obj.get("entries"):
        story.append(Paragraph(f"RASGOS DE ESPECIE: {xml_escape(sp_name.upper())} (TEXTO COMPLETO)", st_sec))
        append_unabridged_block(
            story,
            f"<b>{xml_escape(sp_name + lineage)}</b> <font color='#555E70'>{xml_escape(div_badge_txt(sp_obj))}</font>",
            sp_obj.get("entries", []),
            st_item_title,
            st_body,
            st_bullet,
            st_subhead,
            st_cell,
        )

    if bg_obj and bg_obj.get("entries"):
        story.append(Paragraph(f"TRASFONDO: {xml_escape(bg_name.upper())} (TEXTO COMPLETO)", st_sec))
        append_unabridged_block(
            story,
            f"<b>{xml_escape(bg_name)}</b> <font color='#555E70'>{xml_escape(div_badge_txt(bg_obj))}</font>",
            bg_obj.get("entries", []),
            st_item_title,
            st_body,
            st_bullet,
            st_subhead,
            st_cell,
        )

    # 4. Complete Class Optional Features & Special Orders (Invocations, Metamagic, Maneuvers, Infusions, Pact Boons, Orders)
    special_orders = (sh.get("specialMeta") or {}).get("orders") or []
    chosen_orders = char.get("classSpecialChoices") or {}
    sub_choices_map = char.get("subChoices") or {}

    if active_opts or any(chosen_orders.get(o.get("key")) for o in special_orders):
        story.append(Paragraph("OPCIONES ESPECIALES DE CLASE (TEXTO COMPLETO)", st_sec))
        for ord_def in special_orders:
            val = chosen_orders.get(ord_def.get("key"))
            if val:
                opt_match = next((x for x in ord_def.get("options", []) if x.get("id") == val), None)
                if opt_match:
                    append_unabridged_block(
                        story,
                        f"<b>{xml_escape(opt_match['name'])}</b> <font color='#555E70'>({xml_escape(ord_def.get('title', ''))})</font>",
                        [opt_match.get("desc", "")],
                        st_item_title,
                        st_body,
                        st_bullet,
                        st_subhead,
                        st_cell,
                    )

        seen_pdf_opts: set[str] = set()
        for ao in active_opts:
            opt_obj = ao.get("opt") or {}
            oname = str(opt_obj.get("name", "")).strip()
            scope_key = str(ao.get("scopeKey") or "")
            bound_cantrip = (sub_choices_map.get(scope_key) or {}).get("boundCantrip") or ""
            dedup_opt_k = f"{oname.lower()}|{bound_cantrip.lower()}"
            if not oname or dedup_opt_k in seen_pdf_opts:
                continue
            seen_pdf_opts.add(dedup_opt_k)
            bound_txt = f" — Vinculada a: {bound_cantrip.split('|')[0].title()}" if bound_cantrip else ""
            lead = []
            if opt_obj.get("prerequisiteText"):
                lead.append(Paragraph(f"<i>Requisito: {xml_escape(opt_obj['prerequisiteText'])}</i>", st_body))
            append_unabridged_block(
                story,
                f"<b>{xml_escape(oname + bound_txt)}</b> "
                f"<font color='#555E70'>({xml_escape(ao.get('groupTitle', ''))} · {xml_escape(div_badge_txt(opt_obj))})</font>",
                opt_obj.get("entries", []),
                st_item_title,
                st_body,
                st_bullet,
                st_subhead,
                st_cell,
                extra_lead_paragraphs=lead,
            )

    # 5. Complete Class & Subclass Features (Levels 1..lvl)
    story.append(Paragraph(f"RASGOS DE CLASE Y SUBCLASE — NIVELES 1 A {lvl} (TEXTO COMPLETO)", st_sec))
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
    seen_pdf_cls_feats: set[tuple[str, str]] = set()
    for feat_entry in sh.get("unlockedFeatures", []):
        fn = str(feat_entry.get("name", "")).strip()
        fn_low = fn.lower()
        if not fn or fn_low in skip_pdf_cls_placeholders:
            continue
        raw_sig = str(feat_entry.get("entries", []))
        if (fn_low, raw_sig) in seen_pdf_cls_feats:
            continue
        seen_pdf_cls_feats.add((fn_low, raw_sig))
        append_unabridged_block(
            story,
            f"<b>Nivel {feat_entry.get('level')} — {xml_escape(fn)}</b> "
            f"<font color='#555E70'>({xml_escape(feat_entry.get('origin', ''))} · [{xml_escape(feat_entry.get('source', ''))}])</font>",
            feat_entry.get("entries", []),
            st_item_title,
            st_body,
            st_bullet,
            st_subhead,
            st_cell,
        )

    # 6. Complete Magic Items & Special Equipment Descriptions (for inventory items that carry rules entries)
    described_items = [
        v for v in merged_pdf_inv.values()
        if (v["item"].get("entries") or []) and (v["item"].get("isMagic") or len(str(v["item"].get("entries"))) > 20)
    ]
    if described_items:
        story.append(Paragraph("DESCRIPCIÓN COMPLETA DE OBJETOS Y EQUIPO ESPECIAL", st_sec))
        for v in described_items:
            it_obj = v["item"]
            meta_bits = [it_obj.get("category", "Objeto")]
            if it_obj.get("isMagic") and it_obj.get("rarity") not in ("none", ""):
                meta_bits.append(f"Rareza: {it_obj['rarity']}")
            if it_obj.get("reqAttune"):
                meta_bits.append("Requiere Sintonización")
            if v["equipped"]:
                meta_bits.append("Equipado")
            append_unabridged_block(
                story,
                f"<b>{v['qty']}x {xml_escape(v['name'])}</b> "
                f"<font color='#555E70'>({' · '.join(xml_escape(b) for b in meta_bits)} · {xml_escape(div_badge_txt(it_obj))})</font>",
                it_obj.get("entries", []),
                st_item_title,
                st_body,
                st_bullet,
                st_subhead,
                st_cell,
            )

    # 7. Complete Biographical Details, Personality & Backstory
    det = char.get("details") or {}
    phys_bits = [
        (lbl, det.get(k))
        for lbl, k in [
            ("Edad", "age"),
            ("Altura", "height"),
            ("Peso", "weight"),
            ("Ojos", "eyes"),
            ("Piel", "skin"),
            ("Cabello", "hair"),
        ]
        if det.get(k)
    ]
    bio_fields = [
        (lbl, det.get(k))
        for lbl, k in [
            ("Apariencia", "appearance"),
            ("Personalidad", "personality"),
            ("Ideales", "ideals"),
            ("Vínculos", "bonds"),
            ("Defectos", "flaws"),
            ("Historia Completa (Backstory)", "backstory"),
            ("Notas Adicionales", "notes"),
        ]
        if det.get(k)
    ]
    if phys_bits or bio_fields:
        story.append(Paragraph("APARIENCIA, PERSONALIDAD E HISTORIA COMPLETA", st_sec))
        if phys_bits:
            phys_line = " · ".join(f"<b>{lbl}:</b> {xml_escape(val)}" for lbl, val in phys_bits)
            story.append(Paragraph(phys_line, st_body))
        for label, val in bio_fields:
            paragraphs = [p.strip() for p in str(val).splitlines() if p.strip()]
            if paragraphs:
                story.append(Paragraph(f"<b>{label}:</b> {xml_escape(paragraphs[0])}", st_body))
                for extra_p in paragraphs[1:]:
                    story.append(Paragraph(xml_escape(extra_p), st_body))

    # =========================================================================
    # SPELLCASTING GRIMOIRE: QUICK INDEX + 100% UNABRIDGED SPELL DESCRIPTIONS
    # =========================================================================
    chosen_ids = list(char.get("selectedCantripIds") or []) + list(char.get("preparedSpellIds") or [])
    granted_spells = sh.get("grantedSpells") or []
    sc = sh.get("spellcasting")
    if sc or chosen_ids or granted_spells:
        story.append(PageBreak())
        story.append(Paragraph(f"GRIMORIO Y HOJA DE CONJUROS COMPLETA — {xml_escape(char.get('name', ''))}", st_title))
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
            sp_entry = gs.get("spell") or {}
            sp_nm = str(sp_entry.get("name") or "").strip()
            if not sp_nm:
                continue
            dedup_k = (sp_entry.get("id") or sp_nm).strip().lower()
            src_lbl = str(gs.get("sourceLabel") or "").strip()
            if dedup_k in spells_by_key:
                existing_lbl = spells_by_key[dedup_k][1]
                if src_lbl and src_lbl not in existing_lbl:
                    spells_by_key[dedup_k][1] = f"{existing_lbl} · {src_lbl}" if existing_lbl else src_lbl
            else:
                spells_by_key[dedup_k] = [sp_entry, src_lbl]

        for sid in chosen_ids:
            if sid in sp_lookup:
                sp_entry = sp_lookup[sid]
                dedup_k = (sp_entry.get("id") or sp_entry.get("name") or "").strip().lower()
                if dedup_k and dedup_k not in spells_by_key:
                    spells_by_key[dedup_k] = [sp_entry, ""]

        combined_entries: list[tuple[dict[str, Any], str]] = [
            (pair[0], pair[1]) for pair in spells_by_key.values()
        ]
        combined_entries.sort(key=lambda pair: (pair[0].get("level", 0), pair[0].get("name", "")))

        if combined_entries:
            # 1) Compact Quick-Reference Index Table
            story.append(Paragraph(f"ÍNDICE RÁPIDO DE CONJUROS ({len(combined_entries)})", st_sec))
            sp_rows = [
                [
                    Paragraph("<font color='white'><b>Nv.</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Conjuro</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Escuela</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Tiempo</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Alcance</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Comp.</b></font>", st_cell),
                    Paragraph("<font color='white'><b>Duración</b></font>", st_cell),
                ]
            ]
            for s, origin_tag in combined_entries:
                lv_lbl = "Truco" if s.get("level", 0) == 0 else f"Nv. {s.get('level', 0)}"
                flags = (" [C]" if s.get("concentration") else "") + (" [R]" if s.get("ritual") else "")
                origin_html = f" <font size='6.8' color='#9E2028'>[{xml_escape(origin_tag)}]</font>" if origin_tag else ""
                # Short component code for index table (full material text appears in detailed block below)
                comp_full = str(s.get("components", ""))
                comp_short = comp_full.split("(")[0].strip() + ("*" if "(" in comp_full else "")
                sp_rows.append(
                    [
                        Paragraph(f"<b>{lv_lbl}</b>", st_cell),
                        Paragraph(f"<b>{xml_escape(s['name'])}</b>{flags}{origin_html}", st_cell),
                        Paragraph(xml_escape(s.get("school", "")), st_cell),
                        Paragraph(xml_escape(s.get("time", "")), st_cell),
                        Paragraph(xml_escape(s.get("range", "")), st_cell),
                        Paragraph(xml_escape(comp_short), st_cell),
                        Paragraph(xml_escape(s.get("duration", "")), st_cell),
                    ]
                )
            sp_tbl = Table(
                sp_rows,
                colWidths=[0.50 * inch, 2.15 * inch, 0.90 * inch, 0.95 * inch, 0.85 * inch, 0.65 * inch, 1.60 * inch],
                repeatRows=1,
            )
            sp_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), DARK_SLATE),
                        ("GRID", (0, 0), (-1, -1), 0.45, BORDER_GRAY),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story.append(sp_tbl)
            story.append(Spacer(1, 8))

            # 2) Complete Unabridged Descriptions of Every Spell (including Higher-Level Scaling & Tables)
            story.append(Paragraph("DESCRIPCIÓN COMPLETA DE CONJUROS (SIN RESUMIR)", st_sec))
            for s, origin_tag in combined_entries:
                lv_lbl = f"Truco de {s.get('school', '')}" if s.get("level", 0) == 0 else f"Nivel {s.get('level', 0)} · {s.get('school', '')}"
                if s.get("ritual"):
                    lv_lbl += " (Ritual)"
                origin_note = f" · Origen: {origin_tag}" if origin_tag else ""
                meta_line = Paragraph(
                    f"<b>Tiempo de lanzamiento:</b> {xml_escape(s.get('time', ''))} · "
                    f"<b>Alcance:</b> {xml_escape(s.get('range', ''))} · "
                    f"<b>Componentes:</b> {xml_escape(s.get('components', '—'))} · "
                    f"<b>Duración:</b> {xml_escape(s.get('duration', ''))}",
                    st_body,
                )
                full_spell_entries = list(s.get("entries") or []) + list(s.get("entriesHigherLevel") or [])
                append_unabridged_block(
                    story,
                    f"<b>{xml_escape(s['name'])}</b> "
                    f"<font color='#555E70'>({xml_escape(lv_lbl)}{xml_escape(origin_note)} · {xml_escape(div_badge_txt(s))})</font>",
                    full_spell_entries,
                    st_item_title,
                    st_body,
                    st_bullet,
                    st_subhead,
                    st_cell,
                    extra_lead_paragraphs=[meta_line],
                )

    doc.build(story, onFirstPage=add_page_footer, onLaterPages=add_page_footer)
    return buf.getvalue()
