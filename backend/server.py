"""
FastAPI local backend for Aurora 2024 (D&D 5.5e / 2024 Character Builder).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import uuid
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.paths import (
    APP_DIR as ROOT_DIR,
    CHARACTERS_ROOT,
    FRONTEND_DIR,
    IMAGES_ROOT,
    USER_DATA_DIR as DATA_DIR,
    USER_HOMEBREW_DIR,
    get_compendium_read_path,
)

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

BUILTIN_PORTRAITS_DIR = IMAGES_ROOT / "portraits"
COMPANIONS_IMAGES_DIR = IMAGES_ROOT / "companions"
SYMBOLS_IMAGES_DIR = IMAGES_ROOT / "symbols"

CHARACTERS_DIR = CHARACTERS_ROOT / "saves"
EXPORTS_DIR = CHARACTERS_ROOT / "pdfs"
ROLL20_DIR = CHARACTERS_ROOT / "roll20"
LOCAL_PORTRAITS_DIR = CHARACTERS_ROOT / "portraits"

DATA_DIR.mkdir(parents=True, exist_ok=True)
USER_HOMEBREW_DIR.mkdir(parents=True, exist_ok=True)
CHARACTERS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
ROLL20_DIR.mkdir(parents=True, exist_ok=True)
LOCAL_PORTRAITS_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_SOURCE_DIRS: dict[str, Path] = {
    "custom": LOCAL_PORTRAITS_DIR,
    "portraits": BUILTIN_PORTRAITS_DIR,
    "aurora": BUILTIN_PORTRAITS_DIR,  # backwards-compatible alias for saved characters
    "companions": COMPANIONS_IMAGES_DIR,
    "symbols": SYMBOLS_IMAGES_DIR,
}

app = FastAPI(title="Aurora 2024 - D&D 5.5e Character Builder", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_COMPENDIUM_CACHE: dict[str, Any] | None = None


def get_compendium(reload_disk: bool = False) -> dict[str, Any]:
    global _COMPENDIUM_CACHE
    if _COMPENDIUM_CACHE is not None and not reload_disk:
        return _COMPENDIUM_CACHE
    comp_path = get_compendium_read_path()
    if not comp_path.exists():
        from scripts.sync_5etools import build_compendium
        _COMPENDIUM_CACHE = build_compendium(force_refresh=False)
        return _COMPENDIUM_CACHE
    _COMPENDIUM_CACHE = json.loads(comp_path.read_text(encoding="utf-8"))
    return _COMPENDIUM_CACHE


def filter_compendium_by_sources(compendium: dict[str, Any], enabled_sources: list[str] | None) -> dict[str, Any]:
    """Filter compendium classes, class features, subclasses, feats, items, and spells by enabled book sources."""
    if not enabled_sources:
        return compendium
    allowed = {str(s).strip() for s in enabled_sources if str(s).strip()}
    if not allowed:
        return compendium

    def ok(src: Any) -> bool:
        return not src or str(src) in allowed

    filtered_classes = []
    for c in compendium.get("classes") or []:
        c_src = c.get("source")
        if not ok(c_src):
            continue
        f_by_lvl: dict[str, list[dict[str, Any]]] = {}
        for lv_k, arr in (c.get("featuresByLevel") or {}).items():
            f_by_lvl[lv_k] = [
                f for f in (arr or [])
                if ok(f.get("source")) or f.get("source") == c_src
            ]
        f_subs = []
        for sc in c.get("subclasses") or []:
            sc_src = sc.get("source")
            if not ok(sc_src):
                continue
            sc_copy = dict(sc)
            sc_copy["features"] = [
                sf for sf in (sc.get("features") or [])
                if ok(sf.get("source")) or sf.get("source") in (sc_src, c_src)
            ]
            f_subs.append(sc_copy)

        c_copy = dict(c)
        c_copy["featuresByLevel"] = f_by_lvl
        c_copy["subclasses"] = f_subs
        filtered_classes.append(c_copy)

    out = dict(compendium)
    out["species"] = [x for x in (compendium.get("species") or []) if ok(x.get("source"))]
    out["backgrounds"] = [x for x in (compendium.get("backgrounds") or []) if ok(x.get("source"))]
    out["classes"] = filtered_classes
    out["feats"] = [x for x in (compendium.get("feats") or []) if ok(x.get("source"))]
    out["optionalFeatures"] = [x for x in (compendium.get("optionalFeatures") or []) if ok(x.get("source"))]
    out["items"] = [x for x in (compendium.get("items") or []) if ok(x.get("source"))]
    out["spells"] = [x for x in (compendium.get("spells") or []) if ok(x.get("source"))]
    return out


def safe_slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\-\sáéíóúÁÉÍÓÚñÑ]", "", text or "Personaje").strip()
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned[:60] or "Personaje"


def _dedup_str_list(items: Any, lower_key: bool = True) -> list[str]:
    if not isinstance(items, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in items:
        if not isinstance(raw, str):
            continue
        val = raw.strip()
        if not val:
            continue
        k = val.lower() if lower_key else val
        if k not in seen:
            seen.add(k)
            out.append(val)
    return out


def sanitize_character_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Ensure .aurora2024.json character saves contain zero duplicated selections or items."""
    for str_list_key in (
        "languages",
        "classSkillChoices",
        "speciesSkillChoices",
        "expertiseSkills",
        "weaponMasteries",
        "selectedCantripIds",
        "preparedSpellIds",
        "bonusFeatIds",
    ):
        if str_list_key in payload:
            payload[str_list_key] = _dedup_str_list(payload.get(str_list_key), lower_key=True)

    # Deduplicate optionalFeaturesByGroup while allowing repeatable Lessons of the First Ones
    opt_groups = payload.get("optionalFeaturesByGroup")
    if isinstance(opt_groups, dict):
        repeatable_opts = {"lessons of the first ones|xphb"}
        cleaned_groups: dict[str, list[str]] = {}
        for gk, arr in opt_groups.items():
            if not isinstance(arr, list):
                continue
            seen_opt: set[str] = set()
            grp_out: list[str] = []
            for oid in arr:
                if not isinstance(oid, str) or not oid.strip():
                    continue
                low = oid.strip().lower()
                if low in repeatable_opts or low not in seen_opt:
                    seen_opt.add(low)
                    grp_out.append(oid.strip())
            cleaned_groups[gk] = grp_out
        payload["optionalFeaturesByGroup"] = cleaned_groups

    # Clear deprecated legacy array if grouped map is populated so nothing is stored twice
    if payload.get("optionalFeaturesByGroup"):
        payload["optionalFeatureIds"] = []
    elif "optionalFeatureIds" in payload:
        payload["optionalFeatureIds"] = _dedup_str_list(payload.get("optionalFeatureIds"), lower_key=True)

    # Deduplicate nested subChoices arrays
    sub_choices = payload.get("subChoices")
    if isinstance(sub_choices, dict):
        for sc_val in sub_choices.values():
            if not isinstance(sc_val, dict):
                continue
            if isinstance(sc_val.get("spells"), dict):
                for pk, parr in sc_val["spells"].items():
                    sc_val["spells"][pk] = _dedup_str_list(parr, lower_key=True)
            if isinstance(sc_val.get("skills"), dict):
                for sk, sarr in sc_val["skills"].items():
                    sc_val["skills"][sk] = _dedup_str_list(sarr, lower_key=True)
            if "expertise" in sc_val:
                sc_val["expertise"] = _dedup_str_list(sc_val.get("expertise"), lower_key=True)
            if "tools" in sc_val:
                sc_val["tools"] = _dedup_str_list(sc_val.get("tools"), lower_key=True)

    # Merge identical inventory stacks (same itemId, equipped, attuned) and ensure unique uids
    inv = payload.get("inventory")
    if isinstance(inv, list):
        merged_inv: list[dict[str, Any]] = []
        inv_by_key: dict[tuple[str, bool, bool], dict[str, Any]] = {}
        used_uids: set[str] = set()
        for entry in inv:
            if not isinstance(entry, dict) or not entry.get("itemId"):
                continue
            iid = str(entry["itemId"]).strip().lower()
            eq = bool(entry.get("equipped"))
            att = bool(entry.get("attuned"))
            qty = max(1, int(entry.get("qty") or 1))
            mkey = (iid, eq, att)
            if mkey in inv_by_key:
                inv_by_key[mkey]["qty"] += qty
                continue
            uid = str(entry.get("uid") or f"inv-{uuid.uuid4().hex[:6]}")
            if uid in used_uids:
                uid = f"inv-{uuid.uuid4().hex[:6]}"
            used_uids.add(uid)
            clean_entry = {
                "uid": uid,
                "itemId": entry["itemId"],
                "qty": qty,
                "equipped": eq,
                "attuned": att,
            }
            inv_by_key[mkey] = clean_entry
            merged_inv.append(clean_entry)
        payload["inventory"] = merged_inv

    return payload


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "charactersDir": str(CHARACTERS_DIR),
        "exportsDir": str(EXPORTS_DIR),
        "roll20Dir": str(ROLL20_DIR),
        "imagesDir": str(IMAGES_ROOT),
        "bundledPortraitsFound": BUILTIN_PORTRAITS_DIR.exists(),
    }


@app.get("/api/compendium")
def api_get_compendium() -> JSONResponse:
    comp = get_compendium()
    return JSONResponse(content=comp)


@app.post("/api/sync")
def api_sync_compendium(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    from scripts.sync_5etools import build_compendium
    force = bool((payload or {}).get("forceRefresh", False))
    comp = build_compendium(force_refresh=force)
    global _COMPENDIUM_CACHE
    _COMPENDIUM_CACHE = comp
    return {"status": "synced", "counts": comp["meta"]["counts"], "divisions": comp["meta"].get("divisions", {})}


_HB_CATALOG_CACHE: list[dict[str, Any]] | None = None
_PLAYER_HB_PROPS = ("class", "subclass", "race", "subrace", "background", "feat", "optionalfeature", "spell", "item", "baseitem")


def _load_hb_online_catalog() -> list[dict[str, Any]]:
    global _HB_CATALOG_CACHE
    if _HB_CATALOG_CACHE is not None:
        return _HB_CATALOG_CACHE

    cache_file = DATA_DIR / "raw_cache" / "homebrew__online_catalog.json"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    if cache_file.is_file():
        try:
            _HB_CATALOG_CACHE = json.loads(cache_file.read_text(encoding="utf-8"))
            return _HB_CATALOG_CACHE
        except Exception:
            pass

    hb_base = "https://raw.githubusercontent.com/TheGiddyLimit/homebrew/master/_generated/"
    req_props = urllib.request.Request(hb_base + "index-props.json", headers={"User-Agent": "Aurora2024/2.0"})
    with urllib.request.urlopen(req_props, timeout=25) as r1:
        props_data = json.loads(r1.read().decode("utf-8"))

    req_meta = urllib.request.Request(hb_base + "index-meta.json", headers={"User-Agent": "Aurora2024/2.0"})
    with urllib.request.urlopen(req_meta, timeout=25) as r2:
        meta_data = json.loads(r2.read().decode("utf-8"))

    by_path: dict[str, set[str]] = {}
    for prop in _PLAYER_HB_PROPS:
        for rel_p in (props_data.get(prop) or {}).keys():
            by_path.setdefault(rel_p, set()).add(prop)

    catalog: list[dict[str, Any]] = []
    for rel_p, prop_set in sorted(by_path.items()):
        fname = rel_p.split("/", 1)[-1].replace(".json", "")
        if ";" in fname:
            author_part, title_part = [x.strip() for x in fname.split(";", 1)]
        else:
            author_part, title_part = "", fname.strip()
        m = meta_data.get(rel_p) or meta_data.get(f"{fname}.json") or {}
        names = m.get("n") or [title_part]
        abbrevs = m.get("a") or []
        edition_flag = "2024" if m.get("e") == 1 or "2024" in title_part else "2014 / 5e"
        catalog.append({
            "relPath": rel_p,
            "title": names[0] if names else title_part,
            "author": author_part,
            "abbrev": abbrevs[0] if abbrevs else "",
            "editionHint": edition_flag,
            "contents": sorted(prop_set),
        })

    cache_file.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    _HB_CATALOG_CACHE = catalog
    return catalog


@app.get("/api/homebrew/catalog")
def api_search_homebrew_catalog(q: str = "", prop: str = "") -> dict[str, Any]:
    try:
        catalog = _load_hb_online_catalog()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"No se pudo consultar el catálogo Homebrew de 5e.tools: {exc}")

    installed_files = {p.name.lower() for p in USER_HOMEBREW_DIR.glob("*.json")}
    q_low = q.strip().lower()
    prop_low = prop.strip().lower()

    matches = []
    for entry in catalog:
        if prop_low and prop_low != "all" and prop_low not in entry["contents"]:
            continue
        if q_low:
            hay = f"{entry['title']} {entry['author']} {entry['abbrev']} {entry['relPath']}".lower()
            if q_low not in hay:
                continue
        safe_fn = safe_slug(Path(entry["relPath"]).stem) + ".json"
        matches.append({
            **entry,
            "installed": safe_fn.lower() in installed_files,
            "localFilename": safe_fn,
        })
        if len(matches) >= 80:
            break

    return {"totalCatalog": len(catalog), "results": matches}


@app.post("/api/homebrew/install")
def api_install_homebrew_from_repo(payload: dict[str, Any]) -> dict[str, Any]:
    from scripts.sync_5etools import HOMEBREW_BASE_URL, build_compendium

    rel_path = str((payload or {}).get("relPath") or "").strip()
    if not rel_path or ".." in rel_path or not rel_path.endswith(".json"):
        raise HTTPException(status_code=400, detail="Ruta de paquete Homebrew inválida")

    url = HOMEBREW_BASE_URL + urllib.parse.quote(rel_path)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Aurora2024/2.0"})
        with urllib.request.urlopen(req, timeout=35) as resp:
            raw_bytes = resp.read()
        doc = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error descargando Homebrew desde 5e.tools: {exc}")

    out_name = safe_slug(Path(rel_path).stem) + ".json"
    out_path = USER_HOMEBREW_DIR / out_name
    out_path.write_bytes(raw_bytes)

    new_codes = [
        str(s.get("json")).strip()
        for s in (doc.get("_meta") or {}).get("sources", [])
        if isinstance(s, dict) and s.get("json")
    ]

    comp = build_compendium(force_refresh=False)
    global _COMPENDIUM_CACHE
    _COMPENDIUM_CACHE = comp
    return {
        "status": "installed",
        "filename": out_name,
        "addedSources": new_codes,
        "counts": comp["meta"]["counts"],
    }


@app.post("/api/homebrew/upload")
async def api_upload_homebrew_file(file: UploadFile = File(...)) -> dict[str, Any]:
    from scripts.sync_5etools import build_compendium

    fname = file.filename or "homebrew.json"
    if not fname.lower().endswith(".json"):
        raise HTTPException(status_code=400, detail="El archivo Homebrew debe tener formato .json (estándar 5e.tools)")

    raw_bytes = await file.read()
    try:
        doc = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"JSON inválido: {exc}")

    if not isinstance(doc, dict):
        raise HTTPException(status_code=400, detail="Estructura Homebrew inválida (se esperaba un objeto JSON 5e.tools)")

    out_name = safe_slug(Path(fname).stem) + ".json"
    out_path = USER_HOMEBREW_DIR / out_name
    out_path.write_bytes(raw_bytes)

    new_codes = [
        str(s.get("json")).strip()
        for s in (doc.get("_meta") or {}).get("sources", [])
        if isinstance(s, dict) and s.get("json")
    ]

    comp = build_compendium(force_refresh=False)
    global _COMPENDIUM_CACHE
    _COMPENDIUM_CACHE = comp
    return {
        "status": "uploaded",
        "filename": out_name,
        "addedSources": new_codes,
        "counts": comp["meta"]["counts"],
    }


@app.delete("/api/homebrew/file/{filename}")
def api_delete_homebrew_file(filename: str) -> dict[str, Any]:
    from scripts.sync_5etools import build_compendium

    target = (USER_HOMEBREW_DIR / filename).resolve()
    if not str(target).startswith(str(USER_HOMEBREW_DIR.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Archivo Homebrew no encontrado")
    target.unlink(missing_ok=True)

    comp = build_compendium(force_refresh=False)
    global _COMPENDIUM_CACHE
    _COMPENDIUM_CACHE = comp
    return {"status": "deleted", "filename": filename, "counts": comp["meta"]["counts"]}


@app.get("/api/portraits")
def api_list_portraits() -> dict[str, Any]:
    allowed_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    items: list[dict[str, str]] = []
    seen = set()

    folders_order = [
        (LOCAL_PORTRAITS_DIR, "custom"),
        (BUILTIN_PORTRAITS_DIR, "portraits"),
        (COMPANIONS_IMAGES_DIR, "companions"),
        (SYMBOLS_IMAGES_DIR, "symbols"),
    ]
    for folder, prefix in folders_order:
        if not folder.exists():
            continue
        for f in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
            if f.is_file() and f.suffix.lower() in allowed_exts:
                rel_id = f"{prefix}/{f.name}"
                if rel_id not in seen:
                    seen.add(rel_id)
                    items.append({
                        "id": rel_id,
                        "name": f.stem.replace("-", " ").replace("_", " ").title(),
                        "filename": f.name,
                        "source": prefix,
                        "url": f"/api/portraits/file/{prefix}/{f.name}",
                    })
    return {"portraits": items}


@app.get("/api/portraits/file/{source}/{filename:path}")
def api_get_portrait_file(source: str, filename: str) -> FileResponse:
    base = IMAGE_SOURCE_DIRS.get(source)
    if base is None:
        raise HTTPException(status_code=404, detail="Unknown image category")
    target = (base / filename).resolve()
    if not str(target).startswith(str(base.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Portrait not found")
    return FileResponse(target)


@app.post("/api/portraits/upload")
async def api_upload_portrait(file: UploadFile = File(...)) -> dict[str, Any]:
    ext = Path(file.filename or "portrait.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        raise HTTPException(status_code=400, detail="Unsupported image format")
    stem = safe_slug(Path(file.filename or "portrait").stem)
    out_name = f"{stem}_{uuid.uuid4().hex[:6]}{ext}"
    out_path = LOCAL_PORTRAITS_DIR / out_name
    content = await file.read()
    out_path.write_bytes(content)
    return {
        "id": f"custom/{out_name}",
        "name": stem.replace("_", " ").title(),
        "filename": out_name,
        "source": "custom",
        "url": f"/api/portraits/file/custom/{out_name}",
    }


@app.get("/api/characters")
def api_list_characters() -> dict[str, Any]:
    chars = []
    for f in sorted(CHARACTERS_DIR.glob("*.aurora2024.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            chars.append({
                "id": data.get("id") or f.name.replace(".aurora2024.json", ""),
                "filename": f.name,
                "name": data.get("name") or "Sin Nombre",
                "playerName": data.get("playerName", ""),
                "level": data.get("level", 1),
                "speciesName": data.get("summary", {}).get("speciesName") or data.get("speciesId", ""),
                "className": data.get("summary", {}).get("className") or data.get("classId", ""),
                "subclassName": data.get("summary", {}).get("subclassName") or "",
                "backgroundName": data.get("summary", {}).get("backgroundName") or data.get("backgroundId", ""),
                "portraitUrl": data.get("portraitUrl", ""),
                "updatedAt": data.get("updatedAt") or datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
            })
        except Exception:
            continue
    return {"characters": chars, "directory": str(CHARACTERS_DIR)}


@app.get("/api/characters/{char_id}")
def api_get_character(char_id: str) -> dict[str, Any]:
    for f in CHARACTERS_DIR.glob("*.aurora2024.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            cid = data.get("id") or f.name.replace(".aurora2024.json", "")
            if cid == char_id:
                return data
        except Exception:
            continue
    raise HTTPException(status_code=404, detail="Character not found")


@app.post("/api/characters")
def api_save_character(payload: dict[str, Any]) -> dict[str, Any]:
    payload = sanitize_character_payload(payload)
    char_id = payload.get("id") or uuid.uuid4().hex[:12]
    payload["id"] = char_id
    payload["updatedAt"] = datetime.now().isoformat(timespec="seconds")

    # Remove old file if renamed
    for existing in CHARACTERS_DIR.glob("*.aurora2024.json"):
        try:
            edata = json.loads(existing.read_text(encoding="utf-8"))
            if edata.get("id") == char_id:
                existing.unlink(missing_ok=True)
        except Exception:
            pass

    slug = safe_slug(payload.get("name") or "Personaje")
    out_file = CHARACTERS_DIR / f"{slug}__{char_id}.aurora2024.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "saved", "id": char_id, "path": str(out_file), "updatedAt": payload["updatedAt"]}


@app.delete("/api/characters/{char_id}")
def api_delete_character(char_id: str) -> dict[str, Any]:
    deleted = False
    for existing in CHARACTERS_DIR.glob("*.aurora2024.json"):
        try:
            edata = json.loads(existing.read_text(encoding="utf-8"))
            cid = edata.get("id") or existing.name.replace(".aurora2024.json", "")
            if cid == char_id:
                existing.unlink(missing_ok=True)
                deleted = True
        except Exception:
            pass
    if not deleted:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"status": "deleted", "id": char_id}


@app.post("/api/export/pdf")
def api_export_pdf(payload: dict[str, Any]) -> Response:
    from backend.pdf_exporter import generate_character_pdf

    if isinstance(payload.get("character"), dict):
        payload["character"] = sanitize_character_payload(dict(payload["character"]))

    active_comp = filter_compendium_by_sources(get_compendium(), payload.get("enabledSources"))
    pdf_bytes = generate_character_pdf(
        payload,
        compendium=active_comp,
        images_dirs=IMAGE_SOURCE_DIRS,
    )
    slug = safe_slug(payload.get("character", {}).get("name") or "Personaje")
    out_path = EXPORTS_DIR / f"{slug}_2024.pdf"
    out_path.write_bytes(pdf_bytes)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{slug}_2024.pdf"',
            "X-Saved-Path": str(out_path),
        },
    )


@app.post("/api/export/roll20")
def api_export_roll20(payload: dict[str, Any]) -> Response:
    from backend.roll20_exporter import generate_roll20_json

    if isinstance(payload.get("character"), dict):
        payload["character"] = sanitize_character_payload(dict(payload["character"]))

    active_comp = filter_compendium_by_sources(get_compendium(), payload.get("enabledSources"))
    roll20_obj = generate_roll20_json(
        payload,
        compendium=active_comp,
    )
    json_bytes = json.dumps(roll20_obj, ensure_ascii=False, indent="\t").encode("utf-8")
    slug = safe_slug(payload.get("character", {}).get("name") or "Personaje")
    out_path = ROLL20_DIR / f"{slug}_Roll20.json"
    out_path.write_bytes(json_bytes)

    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{slug}_Roll20.json"',
            "X-Saved-Path": str(out_path),
        },
    )


@app.post("/api/open-folder")
def api_open_folder(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    req_target = (payload or {}).get("target", "saves")
    if req_target in ("exports", "pdfs"):
        target = EXPORTS_DIR
    elif req_target == "roll20":
        target = ROLL20_DIR
    elif req_target == "images":
        target = IMAGES_ROOT
    elif req_target == "homebrew":
        target = USER_HOMEBREW_DIR
    elif req_target == "root":
        target = CHARACTERS_ROOT
    else:
        target = CHARACTERS_DIR
    if os.name == "nt":
        subprocess.Popen(["explorer", str(target)])
    return {"opened": str(target)}


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
