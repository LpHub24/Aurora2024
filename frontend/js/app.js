/**
 * Aurora 2024 — Main Application Controller.
 * Connects the 5e.tools 2024 compendium, rules engine, split master-detail browsers,
 * portrait gallery, local character persistence, and PDF sheet exporter.
 */

import {
  ABILITIES,
  SKILLS,
  STANDARD_ARRAY,
  POINT_BUY_COSTS,
  COMMON_LANGUAGES_2024,
  createBlankCharacter,
  abilityMod,
  formatMod,
  calcPointBuySpent,
  checkOptionalFeaturePrereqs,
  filterSpellsBy5eExpr,
  resolveFeatRef,
  resolveWeaponMasteryProgression,
  computeCharacterSheet,
} from "./engine.js";
import { escapeHtml, renderEntries, renderInline5e, stripTagsPlain } from "./renderer5e.js";

const state = {
  compendium: null,
  enabledSources: new Set(),
  character: createBlankCharacter(),
  sheet: null,
  savedCharacters: [],
  portraits: [],

  mainTab: "build", // "home" | "build" | "sheet" | "sources"
  buildStep: "origins", // "origins" | "class" | "abilities" | "spells" | "equipment" | "details"

  // Sub-view UI states
  originMode: "species", // "species" | "background"
  originSearch: "",
  previewSpeciesId: "human|xphb",
  previewBgId: "soldier|xphb",

  previewClassId: "fighter|xphb",
  classSearch: "",
  wmSearch: "",
  wmPropFilter: "ALL",
  wmMenuOpen: true,
  optSearchByGroup: {},
  previewOptByGroup: {},

  featSearch: "",
  featCategoryFilter: "ALL",
  previewFeatId: "alert|xphb",
  activeFeatSlotTarget: null, // slotKey or "bonus"

  spellSearch: "",
  spellLevelFilter: "ALL",
  spellClassOnly: true,
  previewSpellId: "",

  itemSearch: "",
  itemCategoryFilter: "ALL",
  itemRarityFilter: "ALL",
  previewItemId: "greatsword|xphb",
  portraitCategoryFilter: "portraits",

  // Content Edition / Division Filters ("ALL" | "2024" | "2014" | "homebrew")
  divisionFilters: {
    origins: "ALL",
    class: "ALL",
    opt: "ALL",
    feats: "ALL",
    spells: "ALL",
    items: "ALL",
    sources: "ALL",
  },
  sourcesSearch: "",
};

const SOURCE_DIVISION_MAP = new Map();

function getEntityDivision(entityOrSrc, explicitDiv = "") {
  if (explicitDiv) return explicitDiv;
  if (entityOrSrc && typeof entityOrSrc === "object") {
    if (entityOrSrc.division) return entityOrSrc.division;
    return SOURCE_DIVISION_MAP.get(entityOrSrc.source) || "2024";
  }
  return SOURCE_DIVISION_MAP.get(String(entityOrSrc || "")) || "2024";
}

function renderSourceBadge(source, division = "") {
  const div = getEntityDivision(source, division);
  const tagLabel = div === "homebrew" ? "HB" : div === "2014" ? "2014" : "2024";
  return `<span class="pill-src div-${escapeHtml(div)}" title="División: ${tagLabel === "HB" ? "Homebrew" : `Oficial ${tagLabel}`} · Fuente: ${escapeHtml(source)}"><span class="div-tag">${tagLabel}</span>${escapeHtml(source)}</span>`;
}

function matchesDivision(entity, scope) {
  const activeDiv = state.divisionFilters?.[scope] || "ALL";
  if (activeDiv === "ALL") return true;
  return getEntityDivision(entity) === activeDiv;
}

function renderDivisionFilterBar(scope, pool) {
  const active = state.divisionFilters?.[scope] || "ALL";
  const counts = { ALL: 0, "2024": 0, "2014": 0, homebrew: 0 };
  for (const item of pool || []) {
    counts.ALL++;
    const d = getEntityDivision(item);
    if (counts[d] !== undefined) counts[d]++;
  }
  const chips = [
    { val: "ALL", label: `Todas (${counts.ALL})` },
    { val: "2024", label: `2024 (${counts["2024"]})` },
    { val: "2014", label: `2014 (${counts["2014"]})` },
    { val: "homebrew", label: `Homebrew (${counts.homebrew})` },
  ];
  return `
    <div class="division-filter-bar" role="group" aria-label="Filtrar por edición o división">
      ${chips
        .map(
          (ch) =>
            `<button type="button" class="div-chip ${active === ch.val ? "active" : ""}" data-div-scope="${escapeHtml(scope)}" data-div-val="${ch.val}">${ch.label}</button>`
        )
        .join("")}
    </div>`;
}

function persistEnabledSources() {
  localStorage.setItem("aurora2024_sources_v3", JSON.stringify([...state.enabledSources]));
}

// --- Toast helper ---
function showToast(msg) {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

// --- Universal Nested Sub-Choices Component ("Opciones dentro de opciones") ---
function getSubChoiceObj(scopeKey) {
  if (!state.character.subChoices) state.character.subChoices = {};
  if (!state.character.subChoices[scopeKey]) state.character.subChoices[scopeKey] = {};
  return state.character.subChoices[scopeKey];
}

function renderNestedSubChoiceBox(scopeKey, comp, sh) {
  const schema = sh?.nestedSchemas?.[scopeKey];
  if (!schema) return "";
  if (!schema.hasInteractiveChoices && (!schema.fixedSpellIds || schema.fixedSpellIds.length === 0)) {
    return "";
  }

  const saved = state.character.subChoices?.[scopeKey] || {};
  const blocks = [];

  // 1. Variant selector (e.g. Magic Initiate Cleric/Druid/Wizard when unlocked)
  if (schema.variantOptions?.length > 0 && !schema.lockedVariant) {
    blocks.push(`
      <div style="margin-bottom:8px;">
        <label style="font-size:11.5px;color:var(--text-muted);display:block;margin-bottom:3px;">Lista / Variante (${escapeHtml(schema.entityName)}):</label>
        <select class="input-select" style="max-width:300px;" data-sub-variant="${escapeHtml(scopeKey)}">
          ${schema.variantOptions
            .map((vo) => `<option value="${escapeHtml(vo)}" ${schema.activeVariant === vo ? "selected" : ""}>${escapeHtml(vo)}</option>`)
            .join("")}
        </select>
      </div>`);
  }

  // 2. Spellcasting ability selector (INT / WIS / CHA)
  if (schema.abilityOptions?.length > 0) {
    const curAb = saved.ability || schema.abilityOptions[0];
    blocks.push(`
      <div style="margin-bottom:8px;">
        <label style="font-size:11.5px;color:var(--text-muted);display:block;margin-bottom:3px;">Característica Mágica (${escapeHtml(schema.entityName)}):</label>
        <select class="input-select" style="max-width:220px;" data-sub-ability="${escapeHtml(scopeKey)}">
          ${schema.abilityOptions
            .map((ak) => {
              const abObj = ABILITIES.find((a) => a.key === ak);
              return `<option value="${escapeHtml(ak)}" ${curAb === ak ? "selected" : ""}>${escapeHtml(abObj ? `${abObj.name} (${abObj.short})` : ak.toUpperCase())}</option>`;
            })
            .join("")}
        </select>
      </div>`);
  }

  // 3. Fixed granted spells badges
  if (schema.fixedSpellIds?.length > 0) {
    const pills = schema.fixedSpellIds
      .map((fx) => {
        const sp = comp.spells.find((s) => s.id === fx.id);
        if (!sp) return "";
        return `<button type="button" class="ref-link" data-ref-type="spell" data-ref-name="${escapeHtml(sp.name)}" data-ref-src="${escapeHtml(sp.source)}">${escapeHtml(sp.name)} (${escapeHtml(fx.usage)})</button>`;
      })
      .filter(Boolean)
      .join(" ");
    if (pills) {
      blocks.push(`
        <div style="margin-bottom:8px;font-size:12px;">
          <span style="color:var(--text-muted);">Conjuros otorgados automáticamente:</span> ${pills}
        </div>`);
    }
  }

  // 4. Dynamic Spell Pickers (e.g. Pact of the Tome: 3 Cantrips + 2 Level 1 Ritual Spells!)
  for (const pk of schema.spellPickers || []) {
    const pool = filterSpellsBy5eExpr(comp.spells, pk.expr);
    const chosenArr = saved.spells?.[pk.key] || [];
    const selectsHtml = Array.from({ length: pk.count }, (_, idx) => {
      const curSpId = chosenArr[idx] || "";
      const curSpObj = curSpId ? comp.spells.find((s) => s.id === curSpId) : null;
      return `
        <div style="display:flex;gap:5px;align-items:center;">
          <select class="input-select" data-sub-spell="${escapeHtml(scopeKey)}" data-picker-key="${escapeHtml(pk.key)}" data-picker-idx="${idx}">
            <option value="">-- Elegir #${idx + 1} (${pool.length} disp.) --</option>
            ${pool
              .map((sp) => {
                const dup = chosenArr.some((cid, cIdx) => cIdx !== idx && cid === sp.id);
                return `<option value="${escapeHtml(sp.id)}" ${curSpId === sp.id ? "selected" : ""} ${dup ? "disabled" : ""}>${escapeHtml(sp.name)} (${sp.school}${sp.ritual ? " · Ritual" : ""}) [${sp.source}]</option>`;
              })
              .join("")}
          </select>
          ${
            curSpObj
              ? `<button type="button" class="btn btn-ghost btn-sm" title="Ver descripción del conjuro" data-ref-type="spell" data-ref-name="${escapeHtml(curSpObj.name)}" data-ref-src="${escapeHtml(curSpObj.source)}" onclick="this.classList.add('ref-link')">🔍</button>`
              : ""
          }
        </div>`;
    }).join("");

    const filledCount = chosenArr.filter(Boolean).length;
    blocks.push(`
      <div style="margin-bottom:8px;">
        <div style="font-size:12px;font-weight:600;color:var(--accent-gold);margin-bottom:4px;">
          ✦ ${escapeHtml(pk.label)} (${filledCount}/${pk.count})
        </div>
        <div class="${pk.count > 1 ? "grid-2" : ""}" style="gap:8px;">${selectsHtml}</div>
      </div>`);
  }

  // 5. Warlock Bound Cantrip (Agonizing Blast, Eldritch Spear, Repelling Blast)
  if (schema.cantripBind) {
    const warlockCantrips = comp.spells.filter(
      (s) => s.level === 0 && (s.classes || []).includes("Warlock")
    );
    const curBound = saved.boundCantrip || "";
    blocks.push(`
      <div style="margin-bottom:8px;">
        <label style="font-size:12px;font-weight:600;color:var(--accent-gold);display:block;margin-bottom:4px;">
          ⚡ Truco de Brujo vinculado a ${escapeHtml(schema.entityName)}:
        </label>
        <select class="input-select" style="max-width:320px;" data-sub-cantrip="${escapeHtml(scopeKey)}">
          <option value="">-- Seleccionar Truco de Brujo --</option>
          ${warlockCantrips
            .map(
              (sp) =>
                `<option value="${escapeHtml(sp.id)}" ${curBound === sp.id ? "selected" : ""}>${escapeHtml(sp.name)} (${sp.source})</option>`
            )
            .join("")}
        </select>
      </div>`);
  }

  // 6. Skill Pickers
  for (const skPk of schema.skillPickers || []) {
    const chosenSk = (saved.skills?.[skPk.key] || []).filter(Boolean);
    blocks.push(`
      <div style="margin-bottom:8px;">
        <div style="font-size:12px;font-weight:600;color:var(--accent-gold);margin-bottom:4px;">
          🎯 ${escapeHtml(skPk.label)} (${chosenSk.length}/${skPk.count})
        </div>
        <div class="filter-bar">
          ${skPk.from
            .map((skKey) => {
              const skObj = SKILLS.find((s) => s.key === skKey);
              const active = chosenSk.includes(skKey);
              return `<button type="button" class="btn btn-sm ${active ? "btn-gold" : "btn-ghost"}" data-sub-skill="${escapeHtml(scopeKey)}" data-sk-key="${escapeHtml(skPk.key)}" data-sk-val="${escapeHtml(skKey)}" data-sk-max="${skPk.count}">${escapeHtml(skObj?.name || skKey)}</button>`;
            })
            .join("")}
        </div>
      </div>`);
  }

  // 7. Expertise Pickers
  if (schema.expertiseCount > 0) {
    const chosenExp = (saved.expertise || []).filter(Boolean);
    const profList = SKILLS.filter((s) => sh.proficientSkills.includes(s.key));
    blocks.push(`
      <div style="margin-bottom:8px;">
        <div style="font-size:12px;font-weight:600;color:var(--accent-gold);margin-bottom:4px;">
          ★ Pericia / Expertise de ${escapeHtml(schema.entityName)} (${chosenExp.length}/${schema.expertiseCount})
        </div>
        <div class="filter-bar">
          ${profList
            .map((sk) => {
              const active = chosenExp.includes(sk.key);
              return `<button type="button" class="btn btn-sm ${active ? "btn-crimson" : "btn-ghost"}" data-sub-exp="${escapeHtml(scopeKey)}" data-exp-val="${escapeHtml(sk.key)}" data-exp-max="${schema.expertiseCount}">${escapeHtml(sk.name)}</button>`;
            })
            .join("")}
        </div>
      </div>`);
  }

  // 8. Tool Pickers (Crafter / Musician)
  if (schema.toolPicker) {
    const chosenTools = (saved.tools || []).filter(Boolean);
    blocks.push(`
      <div style="margin-bottom:8px;">
        <div style="font-size:12px;font-weight:600;color:var(--accent-gold);margin-bottom:4px;">
          🛠️ ${escapeHtml(schema.toolPicker.label)} (${chosenTools.length}/${schema.toolPicker.count})
        </div>
        <div class="filter-bar">
          ${schema.toolPicker.from
            .map((tl) => {
              const active = chosenTools.includes(tl);
              return `<button type="button" class="btn btn-sm ${active ? "btn-gold" : "btn-ghost"}" data-sub-tool="${escapeHtml(scopeKey)}" data-tool-val="${escapeHtml(tl)}" data-tool-max="${schema.toolPicker.count}">${escapeHtml(tl)}</button>`;
            })
            .join("")}
        </div>
      </div>`);
  }

  // 9. Weapon Master (+1 Weapon Mastery)
  if (schema.grantsWeaponMastery) {
    blocks.push(`
      <div style="font-size:12px;color:var(--accent-emerald);">
        ✓ +1 Maestría de Arma adicional sumada automáticamente en <strong>2. Clase y Nivel</strong>.
      </div>`);
  }

  if (blocks.length === 0) return "";

  return `
    <div class="nested-subchoice-box" style="margin-top:8px;padding:10px 12px;background:rgba(212,168,83,0.06);border-left:3px solid var(--accent-gold);border-radius:6px;">
      <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.6px;color:var(--text-muted);margin-bottom:6px;">
        Sub-opciones de ${escapeHtml(schema.sourceTitle)}
      </div>
      ${blocks.join("")}
    </div>`;
}

// --- Compendium Filtering by Enabled 2024 Sources ---
function filterEntryRefsBySource(entries, okFn) {
  if (!Array.isArray(entries)) return entries;
  return entries.map((node) => {
    if (!node || typeof node !== "object") return node;
    if (node.type === "options" && Array.isArray(node.entries)) {
      return {
        ...node,
        entries: node.entries.filter((e) => {
          if (e?.type === "refOptionalfeature" && typeof e.optionalfeature === "string") {
            const parts = e.optionalfeature.split("|");
            const optSrc = parts[1] || "XPHB";
            return okFn(optSrc);
          }
          return true;
        }),
      };
    }
    if (Array.isArray(node.entries)) {
      return { ...node, entries: filterEntryRefsBySource(node.entries, okFn) };
    }
    return node;
  });
}

function filteredCompendium() {
  if (!state.compendium) return null;
  const ok = (src) => !src || state.enabledSources.has(src);
  return {
    ...state.compendium,
    species: state.compendium.species.filter((x) => ok(x.source)),
    backgrounds: state.compendium.backgrounds.filter((x) => ok(x.source)),
    classes: state.compendium.classes
      .filter((x) => ok(x.source))
      .map((c) => {
        const filteredFeaturesByLevel = {};
        for (const [lv, arr] of Object.entries(c.featuresByLevel || {})) {
          filteredFeaturesByLevel[lv] = (arr || [])
            .filter((f) => ok(f.source) || f.source === c.source)
            .map((f) => ({
              ...f,
              entries: filterEntryRefsBySource(f.entries, ok),
            }));
        }
        return {
          ...c,
          featuresByLevel: filteredFeaturesByLevel,
          optionalfeatureProgression: (c.optionalfeatureProgression || []).filter((op) => !op.source || ok(op.source)),
          featProgression: (c.featProgression || []).filter((fp) => !fp.source || ok(fp.source)),
          subclasses: (c.subclasses || [])
            .filter((sc) => ok(sc.source))
            .map((sc) => ({
              ...sc,
              features: (sc.features || [])
                .filter((sf) => ok(sf.source) || sf.source === sc.source || sf.source === c.source)
                .map((sf) => ({
                  ...sf,
                  entries: filterEntryRefsBySource(sf.entries, ok),
                })),
              optionalfeatureProgression: (sc.optionalfeatureProgression || []).filter(
                (op) => !op.source || ok(op.source)
              ),
              featProgression: (sc.featProgression || []).filter((fp) => !fp.source || ok(fp.source)),
            })),
        };
      }),
    feats: state.compendium.feats.filter((x) => ok(x.source)),
    optionalFeatures: state.compendium.optionalFeatures.filter((x) => ok(x.source)),
    items: state.compendium.items.filter((x) => ok(x.source)),
    spells: state.compendium.spells.filter((x) => ok(x.source)),
  };
}

function recompute() {
  const comp = filteredCompendium() || state.compendium;
  if (!comp) return;
  state.sheet = computeCharacterSheet(state.character, comp);
}

// --- Initialization ---
async function init() {
  bindGlobalEvents();
  try {
    const [compRes, charsRes, portRes] = await Promise.all([
      fetch("/api/compendium"),
      fetch("/api/characters"),
      fetch("/api/portraits"),
    ]);
    state.compendium = await compRes.json();
    SOURCE_DIVISION_MAP.clear();
    for (const s of state.compendium.sources || []) {
      SOURCE_DIVISION_MAP.set(s.id, s.division || "2024");
    }
    const charsData = await charsRes.json();
    state.savedCharacters = charsData.characters || [];
    const portData = await portRes.json();
    state.portraits = portData.portraits || [];

    // Restore enabled sources from localStorage v3 (or migrate from v2 while unlocking new 2014 & Homebrew defaults)
    const savedSrcV3 = localStorage.getItem("aurora2024_sources_v3");
    if (savedSrcV3) {
      try {
        JSON.parse(savedSrcV3).forEach((s) => state.enabledSources.add(s));
      } catch (_) {}
    } else {
      const legacyV2Raw = localStorage.getItem("aurora2024_sources_v2");
      let legacyV2Set = null;
      if (legacyV2Raw) {
        try {
          legacyV2Set = new Set(JSON.parse(legacyV2Raw));
        } catch (_) {}
      }
      for (const s of state.compendium.sources || []) {
        if (s.division === "2024" && legacyV2Set) {
          if (legacyV2Set.has(s.id)) state.enabledSources.add(s.id);
        } else if (s.defaultEnabled) {
          state.enabledSources.add(s.id);
        }
      }
      persistEnabledSources();
    }
    if (state.enabledSources.size === 0) {
      for (const s of state.compendium.sources || []) {
        if (s.defaultEnabled) state.enabledSources.add(s.id);
      }
    }

    // Restore draft character if present
    const draft = localStorage.getItem("aurora2024_draft");
    if (draft) {
      try {
        state.character = { ...createBlankCharacter(), ...JSON.parse(draft) };
      } catch (_) {}
    } else if (state.portraits.length > 0) {
      state.character.portraitUrl = state.portraits[0].url;
    }

    state.previewSpeciesId = state.character.speciesId || state.compendium.species[0]?.id || "";
    state.previewBgId = state.character.backgroundId || state.compendium.backgrounds[0]?.id || "";
    state.previewClassId = state.character.classId || state.compendium.classes[0]?.id || "";
    state.previewSpellId = state.compendium.spells[0]?.id || "";
    state.previewItemId = state.compendium.items[0]?.id || "";

    renderAll();
  } catch (err) {
    console.error(err);
    document.getElementById("main-viewport").innerHTML = `
      <div class="panel-card">
        <h3 class="panel-title">Error al cargar el compendio</h3>
        <p>${escapeHtml(err.message)}</p>
      </div>`;
  }
}

function persistDraft() {
  try {
    localStorage.setItem("aurora2024_draft", JSON.stringify(state.character));
  } catch (_) {}
}

function renderAll() {
  recompute();
  persistDraft();
  renderRibbonState();
  renderSidebar();
  renderMainViewport();
  renderStatusBar();
}

function renderRibbonState() {
  document.querySelectorAll(".main-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mainTab === state.mainTab);
  });
  const subnav = document.getElementById("build-subnav");
  subnav.classList.toggle("hidden", state.mainTab !== "build");
  document.querySelectorAll(".sub-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.buildStep === state.buildStep);
  });
}

// --- Persistent Left Character Sidebar ---
function renderSidebar() {
  const el = document.getElementById("char-sidebar");
  const sh = state.sheet;
  if (!el || !sh) return;

  const spName = sh.species?.name || "Sin Especie";
  const clName = sh.cls?.name || "Sin Clase";
  const scName = sh.subclass ? ` (${sh.subclass.shortName || sh.subclass.name})` : "";
  const bgName = sh.background?.name || "Sin Trasfondo";

  const abHtml = ABILITIES.map((ab) => {
    const b = sh.breakdown[ab.key];
    return `
      <div class="ab-mini" title="Base ${b.base} | Trasfondo +${b.bgBonus} | ASI/Dotes +${b.asiFeatBonus}">
        <div class="ab-mini-lbl">${ab.short}</div>
        <div class="ab-mini-mod">${formatMod(b.mod)}</div>
        <div class="ab-mini-score">${b.total}</div>
      </div>`;
  }).join("");

  const featsPills = sh.activeFeats.length
    ? sh.activeFeats
        .map((af) => `<span class="pill pill-gold" title="${escapeHtml(af.sourceLabel)}">${escapeHtml(af.feat.name)}</span>`)
        .join("")
    : `<span class="text-muted" style="font-size:12px;">Ninguna dote aún</span>`;

  const masteryPills =
    sh.maxMasteries > 0
      ? sh.activeMasteries.map((m) => `<span class="pill pill-crimson">${escapeHtml(m)}</span>`).join("") ||
        `<span class="pill">0/${sh.maxMasteries} elegidas</span>`
      : "";

  el.innerHTML = `
    <div class="sidebar-drawer-bar">
      <strong style="font-size:12px;color:var(--accent-gold);letter-spacing:0.6px;">RESUMEN DEL PERSONAJE</strong>
      <button type="button" id="btn-close-sidebar" class="btn btn-ghost btn-sm" aria-label="Cerrar resumen">&times; Cerrar</button>
    </div>
    <div class="sidebar-hero">
      <button type="button" class="sidebar-portrait-btn" id="btn-open-portraits" title="Cambiar retrato">
        <img src="${escapeHtml(state.character.portraitUrl || "/api/portraits/file/companions/default-portrait.jpg")}" alt="Retrato" onerror="this.src='data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 80 80%22><rect width=%2280%22 height=%2280%22 fill=%22%23181d2a%22/><text x=%2250%25%22 y=%2254%25%22 fill=%22%23d4a853%22 font-size=%2224%22 text-anchor=%22middle%22 font-family=%22sans-serif%22>D20</text></svg>'" />
      </button>
      <div style="min-width:0;flex:1;">
        <input type="text" id="sidebar-char-name" class="sidebar-name-input" value="${escapeHtml(state.character.name)}" placeholder="Nombre del personaje" />
        <div class="sidebar-meta">
          <strong>Nv. ${sh.level}</strong> · ${escapeHtml(spName)}<br/>
          ${escapeHtml(clName)}${escapeHtml(scName)}<br/>
          Trasfondo: ${escapeHtml(bgName)}
        </div>
      </div>
    </div>

    <div class="stat-CombatGrid">
      <div class="kpi-tile" title="${escapeHtml(sh.acFormula)}">
        <div class="kpi-val">${sh.ac}</div>
        <div class="kpi-lbl">CA</div>
      </div>
      <div class="kpi-tile" title="Dado de golpe d${sh.hd}">
        <div class="kpi-val">${sh.maxHp}</div>
        <div class="kpi-lbl">PV Máx</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">${formatMod(sh.initiative)}</div>
        <div class="kpi-lbl">Iniciativa</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">${sh.speed} ft</div>
        <div class="kpi-lbl">Velocidad</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">+${sh.profBonus}</div>
        <div class="kpi-lbl">Competencia</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val">${sh.passivePerception}</div>
        <div class="kpi-lbl">Perc. Pasiva</div>
      </div>
    </div>
    <div style="font-size:11px;color:var(--text-muted);text-align:center;margin-top:-6px;">
      CA: <strong style="color:var(--accent-gold);">${escapeHtml(sh.acFormula)}</strong>
    </div>

    <div class="sidebar-section-title">Características</div>
    <div class="ability-mini-grid">${abHtml}</div>

    <div class="sidebar-section-title">Dotes Activas (${sh.activeFeats.length})</div>
    <div class="sidebar-pills">${featsPills}</div>

    ${sh.maxMasteries > 0 ? `<div class="sidebar-section-title">Maestrías de Arma (${sh.activeMasteries.length}/${sh.maxMasteries})</div><div class="sidebar-pills">${masteryPills}</div>` : ""}

    ${
      sh.optionalFeatureGroups?.length
        ? sh.optionalFeatureGroups
            .filter((g) => g.unlocked)
            .map(
              (g) => `
              <div class="sidebar-section-title">${escapeHtml(g.title.split("(")[0].trim())} (${g.selectedIds.length}/${g.maxCount})</div>
              <div class="sidebar-pills">
                ${
                  g.selectedObjects.length
                    ? g.selectedObjects.map((o) => `<span class="pill pill-crimson">${escapeHtml(o.name)}</span>`).join("")
                    : `<span class="pill">0/${g.maxCount} elegidas</span>`
                }
              </div>`
            )
            .join("")
        : ""
    }

    ${
      sh.spellcasting
        ? `
      <div class="sidebar-section-title">Lanzamiento de Conjuros (${sh.spellcasting.abilityShort})</div>
      <div class="sidebar-pills">
        <span class="pill pill-gold">CD ${sh.spellcasting.saveDc}</span>
        <span class="pill pill-gold">Ataque ${sh.spellcasting.attackBonus}</span>
        <span class="pill">Prep: ${(state.character.preparedSpellIds || []).length}/${sh.spellcasting.maxPrepared}</span>
      </div>`
        : ""
    }
  `;

  document.getElementById("sidebar-char-name")?.addEventListener("input", (e) => {
    state.character.name = e.target.value;
    persistDraft();
  });
  document.getElementById("btn-open-portraits")?.addEventListener("click", openPortraitDialog);
  document.getElementById("btn-close-sidebar")?.addEventListener("click", () => toggleSidebarDrawer(false));
}

function toggleSidebarDrawer(forceState) {
  const shell = document.getElementById("app-shell");
  const toggleBtn = document.getElementById("btn-toggle-sidebar");
  if (!shell) return;
  const next = typeof forceState === "boolean" ? forceState : !shell.classList.contains("sidebar-open");
  shell.classList.toggle("sidebar-open", next);
  if (toggleBtn) toggleBtn.setAttribute("aria-expanded", next ? "true" : "false");
}

function renderStatusBar() {
  const sh = state.sheet;
  if (!sh) return;
  const warnEl = document.getElementById("status-warnings");
  const leftEl = document.getElementById("status-left");
  leftEl.textContent = `${state.character.name || "Sin nombre"} — Nivel ${sh.level} ${sh.species?.name || ""} ${sh.cls?.name || ""}`;

  if (sh.warnings.length === 0) {
    warnEl.innerHTML = `<span class="ok-chip">✓ Personaje válido según reglas D&D 2024</span>`;
  } else {
    warnEl.innerHTML = sh.warnings
      .slice(0, 3)
      .map((w) => `<span class="warn-chip">⚠ ${escapeHtml(w)}</span>`)
      .join("");
  }
}

let _lastViewKey = "";

// --- Main Viewport Router ---
function renderMainViewport() {
  const vp = document.getElementById("main-viewport");
  if (!vp || !state.compendium) return;

  const viewKey = `${state.mainTab}:${state.buildStep}:${state.originMode}`;
  const sameView = viewKey === _lastViewKey;
  const listScrolls = sameView
    ? Array.from(vp.querySelectorAll(".browser-list")).map((el) => el.scrollTop)
    : [];
  _lastViewKey = viewKey;

  if (state.mainTab === "home") {
    renderHomeView(vp);
  } else if (state.mainTab === "sources") {
    renderSourcesView(vp);
  } else if (state.mainTab === "sheet") {
    renderCharacterSheetView(vp);
  } else {
    if (state.buildStep === "origins") renderOriginsStep(vp);
    else if (state.buildStep === "class") renderClassStep(vp);
    else if (state.buildStep === "abilities") renderAbilitiesStep(vp);
    else if (state.buildStep === "spells") renderSpellsStep(vp);
    else if (state.buildStep === "equipment") renderEquipmentStep(vp);
    else if (state.buildStep === "details") renderDetailsStep(vp);
  }

  if (sameView && listScrolls.length) {
    vp.querySelectorAll(".browser-list").forEach((el, i) => {
      if (listScrolls[i] !== undefined) el.scrollTop = listScrolls[i];
    });
  }
}

// ============================================================================
// HOME VIEW: Character Vault
// ============================================================================
function renderHomeView(vp) {
  const counts = state.compendium.meta?.counts || {};
  const cardsHtml = state.savedCharacters.length
    ? state.savedCharacters
        .map(
          (c) => `
        <div class="char-card">
          <img class="char-card-img" src="${escapeHtml(c.portraitUrl || "/api/portraits/file/companions/default-portrait.jpg")}" alt="" onerror="this.style.opacity=0.2" />
          <div style="flex:1;min-width:0;">
            <div style="font-weight:800;font-size:15px;">${escapeHtml(c.name)}</div>
            <div style="font-size:12px;color:var(--text-muted);margin:2px 0 8px;">
              Nv. ${c.level} · ${escapeHtml(c.speciesName)} · ${escapeHtml(c.className)}${c.subclassName ? ` (${escapeHtml(c.subclassName)})` : ""}
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              <button type="button" class="btn btn-gold btn-sm" data-load-char="${escapeHtml(c.id)}">Cargar</button>
              <button type="button" class="btn btn-danger btn-sm" data-del-char="${escapeHtml(c.id)}">Eliminar</button>
            </div>
          </div>
        </div>`
        )
        .join("")
    : `<div class="panel-card"><p style="margin:0;color:var(--text-muted);">Aún no tienes personajes guardados en Aurora 2024. ¡Crea uno en la pestaña <strong>CONSTRUCCIÓN</strong> y pulsa <strong>Guardar</strong>!</p></div>`;

  vp.innerHTML = `
    <div class="panel-card">
      <div class="panel-header">
        <div>
          <h2 class="panel-title">Mis Personajes D&amp;D 5.5e / 2024</h2>
          <div style="font-size:11.5px;color:var(--text-muted);">Guardados en <code>characters/saves</code> · Hojas PDF en <code>characters/pdfs</code> · Roll20 JSON en <code>characters/roll20</code></div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-open-saves-dir">📁 Carpeta Personajes (saves)</button>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-open-pdfs-dir">📄 Carpeta PDFs (pdfs)</button>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-open-roll20-dir" style="border-color:var(--accent-gold);color:var(--accent-gold);">🎲 Carpeta Roll20 (roll20)</button>
          <button type="button" class="btn btn-crimson btn-sm" id="btn-home-create">+ Nuevo Personaje 2024</button>
        </div>
      </div>
      <div class="char-gallery">${cardsHtml}</div>
    </div>

    <div class="panel-card">
      <div class="panel-header">
        <h3 class="panel-title">Compendio Multi-Edición 5e.tools (2024 · 2014 · Homebrew)</h3>
        <div class="filter-bar">
          ${renderSourceBadge("Oficial", "2024")}
          ${renderSourceBadge("Clásico", "2014")}
          ${renderSourceBadge("Comunidad", "homebrew")}
        </div>
      </div>
      <div class="filter-bar">
        <span class="pill pill-gold">${counts.species || 0} Especies y Subrazas</span>
        <span class="pill pill-gold">${counts.backgrounds || 0} Trasfondos</span>
        <span class="pill pill-gold">${counts.classes || 0} Clases (${counts.subclasses || 0} Subclases)</span>
        <span class="pill pill-gold">${counts.feats || 0} Dotes</span>
        <span class="pill pill-gold">${counts.optionalFeatures || 0} Opciones de Clase</span>
        <span class="pill pill-gold">${counts.items || 0} Objetos y Armas</span>
        <span class="pill pill-gold">${counts.spells || 0} Conjuros</span>
      </div>
    </div>
  `;

  vp.querySelector("#btn-home-create")?.addEventListener("click", () => {
    createNewCharacterFlow();
  });
  vp.querySelector("#btn-open-saves-dir")?.addEventListener("click", async () => {
    await fetch("/api/open-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: "saves" }),
    });
  });
  vp.querySelector("#btn-open-pdfs-dir")?.addEventListener("click", async () => {
    await fetch("/api/open-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: "pdfs" }),
    });
  });
  vp.querySelector("#btn-open-roll20-dir")?.addEventListener("click", async () => {
    await fetch("/api/open-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: "roll20" }),
    });
  });
  vp.querySelectorAll("[data-load-char]").forEach((btn) => {
    btn.addEventListener("click", () => loadCharacterById(btn.dataset.loadChar));
  });
  vp.querySelectorAll("[data-del-char]").forEach((btn) => {
    btn.addEventListener("click", () => deleteCharacterById(btn.dataset.delChar));
  });
}

// ============================================================================
// SOURCES VIEW: 3-Division Manager (2024 Official · 2014 Official · Homebrew)
// ============================================================================
function refreshSourceMapFromCompendium() {
  SOURCE_DIVISION_MAP.clear();
  for (const s of state.compendium?.sources || []) {
    SOURCE_DIVISION_MAP.set(s.id, s.division || "2024");
  }
}

async function openHomebrewRepoDialog() {
  const dlg = document.getElementById("hb-catalog-dialog");
  const searchInp = document.getElementById("hb-repo-search");
  const propSel = document.getElementById("hb-repo-prop");
  const resultsEl = document.getElementById("hb-repo-results");
  if (!dlg || !resultsEl) return;

  dlg.showModal();
  const runSearch = async () => {
    const q = searchInp?.value || "";
    const prop = propSel?.value || "all";
    resultsEl.innerHTML = `<div style="color:var(--text-muted);padding:12px;">Consultando índice Homebrew de 5e.tools...</div>`;
    try {
      const res = await fetch(`/api/homebrew/catalog?q=${encodeURIComponent(q)}&prop=${encodeURIComponent(prop)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (!data.results?.length) {
        resultsEl.innerHTML = `<div style="color:var(--text-muted);padding:12px;">No se encontraron paquetes Homebrew para esa búsqueda.</div>`;
        return;
      }
      resultsEl.innerHTML = `
        <div style="font-size:11.5px;color:var(--text-muted);margin-bottom:4px;">
          Mostrando ${data.results.length} de ${data.totalCatalog} paquetes Homebrew de jugador disponibles en 5e.tools:
        </div>
        ${data.results
          .map(
            (item) => `
          <div class="list-row" style="cursor:default;">
            <div>
              <div class="list-row-title">
                ${escapeHtml(item.title)}
                ${item.author ? `<span style="font-weight:400;color:var(--text-muted);"> — ${escapeHtml(item.author)}</span>` : ""}
                ${item.abbrev ? renderSourceBadge(item.abbrev, "homebrew") : ""}
              </div>
              <div class="list-row-sub">
                Edición: <strong>${escapeHtml(item.editionHint)}</strong> · Incluye: ${escapeHtml(item.contents.join(", "))}
              </div>
            </div>
            <button
              type="button"
              class="btn btn-sm ${item.installed ? "btn-gold" : "btn-crimson"}"
              data-install-hb="${escapeHtml(item.relPath)}"
              ${item.installed ? "disabled" : ""}
            >
              ${item.installed ? "✓ Instalado" : "+ Instalar"}
            </button>
          </div>`
          )
          .join("")}`;

      resultsEl.querySelectorAll("[data-install-hb]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const relPath = btn.dataset.installHb;
          btn.disabled = true;
          btn.textContent = "Descargando...";
          try {
            const instRes = await fetch("/api/homebrew/install", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ relPath }),
            });
            if (!instRes.ok) throw new Error(await instRes.text());
            const instData = await instRes.json();
            const cRes = await fetch("/api/compendium");
            state.compendium = await cRes.json();
            refreshSourceMapFromCompendium();
            (instData.addedSources || []).forEach((code) => state.enabledSources.add(code));
            persistEnabledSources();
            btn.className = "btn btn-sm btn-gold";
            btn.textContent = "✓ Instalado";
            showToast(`Homebrew instalado: ${(instData.addedSources || [instData.filename]).join(", ")}`);
            renderAll();
          } catch (err) {
            btn.disabled = false;
            btn.textContent = "+ Instalar";
            showToast("Error instalando Homebrew: " + err.message);
          }
        });
      });
    } catch (err) {
      resultsEl.innerHTML = `<div style="color:#ff8088;padding:12px;">No se pudo conectar al repositorio online: ${escapeHtml(err.message)}</div>`;
    }
  };

  if (!dlg.dataset.bound) {
    dlg.dataset.bound = "1";
    let timer = null;
    searchInp?.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(runSearch, 240);
    });
    propSel?.addEventListener("change", runSearch);
  }
  runSearch();
}

function renderSourcesView(vp) {
  const allSources = state.compendium.sources || [];
  const sq = (state.sourcesSearch || "").trim().toLowerCase();
  const activeDivFilter = state.divisionFilters.sources || "ALL";

  const divisionsMeta = [
    {
      key: "2024",
      title: "División 1 · Contenido Oficial D&D 2024 (5.5e)",
      subtitle: "Manuales Core 2024 (XPHB, XDMG), Suplementos 2025–2026 y D&D Beyond Drops.",
      cardClass: "div-card-2024",
    },
    {
      key: "2014",
      title: "División 2 · Contenido Oficial D&D 2014 (5e Clásico)",
      subtitle: "PHB 2014, Xanathar (XGE), Tasha (TCE), Fizban (FTD), Eberron (ERLW), Wildemount, Escenarios y Aventuras.",
      cardClass: "div-card-2014",
    },
    {
      key: "homebrew",
      title: "División 3 · Contenido Homebrew y Terceros (5e.tools & Personalizado)",
      subtitle: "Clases, subclases, razas, dotes, conjuros y objetos de la comunidad 5e.tools o archivos .json propios.",
      cardClass: "div-card-homebrew",
    },
  ];

  const renderSourceRow = (s) => {
    const checked = state.enabledSources.has(s.id) ? "checked" : "";
    const delBtn = s.isCustomFile && s.filename
      ? `<button type="button" class="btn btn-danger btn-sm" data-del-hb-file="${escapeHtml(s.filename)}" title="Desinstalar archivo Homebrew">&times;</button>`
      : "";
    return `
      <div class="list-row" style="cursor:default;">
        <label style="display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;cursor:pointer;min-width:0;">
          <div style="min-width:0;">
            <div class="list-row-title">${escapeHtml(s.name)} ${renderSourceBadge(s.id, s.division)}</div>
            <div class="list-row-sub">${escapeHtml(s.group)} · ${escapeHtml(s.published || "")}</div>
          </div>
          <input type="checkbox" data-toggle-source="${escapeHtml(s.id)}" ${checked} style="width:18px;height:18px;flex-shrink:0;" />
        </label>
        ${delBtn}
      </div>`;
  };

  const sectionsHtml = divisionsMeta
    .filter((dm) => activeDivFilter === "ALL" || activeDivFilter === dm.key)
    .map((dm) => {
      const divSources = allSources.filter((s) => (s.division || "2024") === dm.key);
      const visibleSources = divSources.filter(
        (s) =>
          !sq ||
          s.name.toLowerCase().includes(sq) ||
          s.id.toLowerCase().includes(sq) ||
          (s.group || "").toLowerCase().includes(sq)
      );
      const enabledCount = divSources.filter((s) => state.enabledSources.has(s.id)).length;

      const extraControls =
        dm.key === "homebrew"
          ? `
            <label class="btn btn-gold btn-sm" style="cursor:pointer;">
              📤 Subir Homebrew (.json)
              <input type="file" id="hb-upload-input" accept=".json,application/json" hidden />
            </label>
            <button type="button" class="btn btn-crimson btn-sm" id="btn-open-hb-repo">🌐 Repositorio 5e.tools Online</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-open-hb-folder">📁 Carpeta Homebrew</button>
          `
          : dm.key === "2014"
          ? `<button type="button" class="btn btn-ghost btn-sm" data-bulk-div="2014-defaults">Solo Libros Principales 2014</button>`
          : "";

      return `
        <div class="panel-card sources-division-card ${dm.cardClass}">
          <div class="panel-header">
            <div>
              <h3 class="panel-title">${escapeHtml(dm.title)} — <span style="color:#fff;">${enabledCount}/${divSources.length}</span> activas</h3>
              <div style="font-size:12px;color:var(--text-muted);">${escapeHtml(dm.subtitle)}</div>
            </div>
            <div class="filter-bar">
              ${extraControls}
              <button type="button" class="btn btn-ghost btn-sm" data-bulk-div="${dm.key}" data-bulk-mode="on">✓ Activar Todo</button>
              <button type="button" class="btn btn-ghost btn-sm" data-bulk-div="${dm.key}" data-bulk-mode="off">Desactivar Todo</button>
            </div>
          </div>
          <div class="sources-grid">
            ${visibleSources.length ? visibleSources.map(renderSourceRow).join("") : `<div style="color:var(--text-muted);font-size:12.5px;">Sin resultados para "${escapeHtml(state.sourcesSearch)}" en esta división.</div>`}
          </div>
        </div>`;
    })
    .join("");

  vp.innerHTML = `
    <div class="panel-card">
      <div class="panel-header">
        <div>
          <h2 class="panel-title">Gestor de Fuentes y Ediciones 5e.tools (2024 · 2014 · Homebrew)</h2>
          <div style="font-size:12px;color:var(--text-muted);">
            Filtra y combina libremente libros oficiales de 2024, manuales clásicos de 2014 y paquetes Homebrew.
          </div>
        </div>
        <button type="button" class="btn btn-gold" id="btn-resync-5etools">🔄 Sincronizar con 5e.tools</button>
      </div>
      <div class="toolbar-split">
        ${renderDivisionFilterBar("sources", allSources)}
        <input type="search" id="sources-search-input" class="input-search" placeholder="Buscar fuente (PHB, Tasha, Xanathar, Tal'Dorei, Blood Hunter...)" value="${escapeHtml(state.sourcesSearch)}" />
      </div>
    </div>
    ${sectionsHtml}
  `;

  vp.querySelector("#sources-search-input")?.addEventListener("input", (e) => {
    state.sourcesSearch = e.target.value;
    const caret = e.target.selectionStart;
    renderMainViewport();
    const inp = document.getElementById("sources-search-input");
    if (inp) {
      inp.focus();
      inp.setSelectionRange(caret, caret);
    }
  });

  vp.querySelectorAll("[data-toggle-source]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const id = cb.dataset.toggleSource;
      if (cb.checked) state.enabledSources.add(id);
      else if (state.enabledSources.size > 1) state.enabledSources.delete(id);
      else cb.checked = true;
      persistEnabledSources();
      renderAll();
    });
  });

  vp.querySelectorAll("[data-bulk-div]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetDiv = btn.dataset.bulkDiv;
      const mode = btn.dataset.bulkMode;
      if (targetDiv === "2014-defaults") {
        for (const s of allSources) {
          if (s.division === "2014") {
            if (s.defaultEnabled) state.enabledSources.add(s.id);
            else state.enabledSources.delete(s.id);
          }
        }
      } else {
        for (const s of allSources) {
          if ((s.division || "2024") === targetDiv) {
            if (mode === "on") {
              if (targetDiv === "2024" && (s.id === "WoW" || s.id === "ICC")) continue;
              state.enabledSources.add(s.id);
            } else {
              state.enabledSources.delete(s.id);
            }
          }
        }
      }
      if (state.enabledSources.size === 0 && allSources[0]) {
        state.enabledSources.add("XPHB");
      }
      persistEnabledSources();
      renderAll();
    });
  });

  vp.querySelector("#btn-open-hb-repo")?.addEventListener("click", openHomebrewRepoDialog);
  vp.querySelector("#btn-open-hb-folder")?.addEventListener("click", async () => {
    await fetch("/api/open-folder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target: "homebrew" }),
    });
  });

  vp.querySelector("#hb-upload-input")?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    showToast(`Importando Homebrew ${file.name}...`);
    try {
      const res = await fetch("/api/homebrew/upload", { method: "POST", body: fd });
      if (!res.ok) throw new Error(await res.text());
      const upData = await res.json();
      const cRes = await fetch("/api/compendium");
      state.compendium = await cRes.json();
      refreshSourceMapFromCompendium();
      (upData.addedSources || []).forEach((code) => state.enabledSources.add(code));
      persistEnabledSources();
      showToast(`Homebrew importado: ${(upData.addedSources || [upData.filename]).join(", ")}`);
      renderAll();
    } catch (err) {
      showToast("Error al importar Homebrew: " + err.message);
    }
  });

  vp.querySelectorAll("[data-del-hb-file]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const fn = btn.dataset.delHbFile;
      if (!fn) return;
      try {
        const res = await fetch(`/api/homebrew/file/${encodeURIComponent(fn)}`, { method: "DELETE" });
        if (!res.ok) throw new Error(await res.text());
        const cRes = await fetch("/api/compendium");
        state.compendium = await cRes.json();
        refreshSourceMapFromCompendium();
        showToast(`Paquete Homebrew desinstalado: ${fn}`);
        renderAll();
      } catch (err) {
        showToast("Error al eliminar Homebrew: " + err.message);
      }
    });
  });

  vp.querySelector("#btn-resync-5etools")?.addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Sincronizando con 5e.tools...";
    try {
      await fetch("/api/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ forceRefresh: false }),
      });
      const res = await fetch("/api/compendium");
      state.compendium = await res.json();
      refreshSourceMapFromCompendium();
      showToast("Compendio 2024 + 2014 + Homebrew sincronizado correctamente");
      renderAll();
    } catch (err) {
      showToast("Error al sincronizar: " + err.message);
      btn.disabled = false;
      btn.textContent = "🔄 Sincronizar con 5e.tools";
    }
  });
}

// ============================================================================
// STEP 1: ORIGINS (Species & Background Master-Detail)
// ============================================================================
function renderOriginsStep(vp) {
  const comp = filteredCompendium();
  const isSpecies = state.originMode === "species";
  const q = state.originSearch.trim().toLowerCase();

  const basePool = isSpecies ? comp.species : comp.backgrounds;
  const searchPool = basePool.filter(
    (x) => !q || x.name.toLowerCase().includes(q) || x.source.toLowerCase().includes(q)
  );
  const items = searchPool.filter((x) => matchesDivision(x, "origins"));

  const previewId = isSpecies ? state.previewSpeciesId : state.previewBgId;
  const activeChosenId = isSpecies ? state.character.speciesId : state.character.backgroundId;
  const previewObj =
    items.find((x) => x.id === previewId) ||
    basePool.find((x) => x.id === previewId) ||
    items[0];

  const listHtml = items
    .map((it) => {
      const isPreview = previewObj?.id === it.id;
      const isChosen = activeChosenId === it.id;
      const subText = isSpecies
        ? `Vel. ${it.speed} ft · Tam. ${(it.sizes || ["M"]).join("/")}${it.darkvision ? ` · Visión Osc. ${it.darkvision} ft` : ""}${it.racialAsi?.summary ? ` · ASI: ${it.racialAsi.summary}` : ""}`
        : `Hab: ${(it.skills || []).join(", ") || "Varias"}${it.has2024Asi ? ` · Caract: ${(it.allowedAbilities || []).map((a) => a.toUpperCase()).join("/")}` : " · Trasfondo Clásico"}`;
      return `
        <button type="button" class="list-row ${isPreview ? "selected" : ""}" data-preview-origin="${escapeHtml(it.id)}">
          <div>
            <div class="list-row-title">${isChosen ? "★ " : ""}${escapeHtml(it.name)}</div>
            <div class="list-row-sub">${escapeHtml(subText)}</div>
          </div>
          ${renderSourceBadge(it.source, it.division)}
        </button>`;
    })
    .join("");

  let detailHtml = "";
  if (previewObj && isSpecies) {
    const isChosen = state.character.speciesId === previewObj.id;
    const originFeatsOptions = comp.feats
      .filter((f) => f.category === "O")
      .map(
        (f) =>
          `<option value="${escapeHtml(f.id)}" ${state.character.humanBonusOriginFeatId === f.id ? "selected" : ""}>${escapeHtml(f.name)} (${f.source})</option>`
      )
      .join("");
    const anyFeatsOptions = previewObj.grantsAnyFeat
      ? comp.feats
          .filter((f) => ["G", "O", "PPact", "D"].includes(f.category))
          .map(
            (f) =>
              `<option value="${escapeHtml(f.id)}" ${state.character.speciesBonusFeatId === f.id ? "selected" : ""}>[${(f.division || "2024").toUpperCase()}] ${escapeHtml(f.name)} (${f.source})</option>`
          )
          .join("")
      : "";

    detailHtml = `
      <div class="panel-header">
        <div>
          <h2 class="panel-title" style="font-size:20px;">${escapeHtml(previewObj.name)} ${renderSourceBadge(previewObj.source, previewObj.division)}</h2>
          <div style="font-size:12.5px;color:var(--text-muted);">
            Tipo: ${(previewObj.creatureTypes || ["humanoid"]).join(", ")} · Velocidad: ${previewObj.speed} ft · Tamaño: ${(previewObj.sizes || ["M"]).join(" o ")}
            ${previewObj.darkvision ? ` · Visión en la Oscuridad: ${previewObj.darkvision} ft` : ""}
            ${previewObj.racialAsi?.summary ? ` · <strong>Bono Racial 2014: ${escapeHtml(previewObj.racialAsi.summary)}</strong>` : ""}
          </div>
        </div>
        <button type="button" class="btn ${isChosen ? "btn-gold" : "btn-crimson"}" id="btn-select-species">
          ${isChosen ? "✓ Especie Seleccionada" : `Elegir ${escapeHtml(previewObj.name)}`}
        </button>
      </div>

      ${
        isChosen
          ? `
        <div class="panel-card" style="background:var(--bg-card);">
          <div style="font-weight:700;color:var(--accent-gold);margin-bottom:10px;">Opciones de Especie (${escapeHtml(previewObj.name)})</div>
          <div class="grid-3">
            <div>
              <label style="font-size:12px;color:var(--text-muted);">Tamaño</label>
              <select id="sel-species-size" class="input-select">
                ${(previewObj.sizes || ["M"]).map((sz) => `<option value="${sz}" ${state.character.speciesSize === sz ? "selected" : ""}>${sz === "S" ? "Pequeño (Small)" : "Mediano (Medium)"}</option>`).join("")}
              </select>
            </div>
            ${
              previewObj.lineages?.length
                ? `
              <div>
                <label style="font-size:12px;color:var(--text-muted);">Linaje / Legado</label>
                <select id="sel-species-lineage" class="input-select">
                  <option value="">-- Seleccionar Linaje --</option>
                  ${previewObj.lineages.map((l) => `<option value="${escapeHtml(l.name)}" ${state.character.speciesLineage === l.name ? "selected" : ""}>${escapeHtml(l.name)}</option>`).join("")}
                </select>
              </div>`
                : ""
            }
            ${
              previewObj.ancestryOptions?.length
                ? `
              <div>
                <label style="font-size:12px;color:var(--text-muted);">Ancestro</label>
                <select id="sel-species-ancestry" class="input-select">
                  <option value="">-- Seleccionar Ancestro --</option>
                  ${previewObj.ancestryOptions.map((a) => `<option value="${escapeHtml(a)}" ${state.character.speciesAncestry === a ? "selected" : ""}>${escapeHtml(a)}</option>`).join("")}
                </select>
              </div>`
                : ""
            }
            ${
              previewObj.grantsOriginFeat
                ? `
              <div>
                <label style="font-size:12px;color:var(--text-muted);">Dote de Origen Versátil (Humano 2024)</label>
                <select id="sel-human-feat" class="input-select">${originFeatsOptions}</select>
              </div>`
                : ""
            }
            ${
              previewObj.grantsAnyFeat
                ? `
              <div>
                <label style="font-size:12px;color:var(--text-muted);">Dote Inicial Libre (${escapeHtml(previewObj.name)})</label>
                <select id="sel-species-any-feat" class="input-select">${anyFeatsOptions}</select>
              </div>`
                : ""
            }
          </div>
          <div style="margin-top:10px;">
            <label style="font-size:12px;color:var(--text-muted);">Idiomas Conocidos</label>
            <div class="filter-bar" style="margin-top:5px;">
              ${COMMON_LANGUAGES_2024.map((lang) => {
                const active = (state.character.languages || []).includes(lang);
                return `<button type="button" class="btn btn-sm ${active ? "btn-gold" : "btn-ghost"}" data-toggle-lang="${escapeHtml(lang)}">${escapeHtml(lang)}</button>`;
              }).join("")}
            </div>
          </div>
          ${renderNestedSubChoiceBox("species", comp, state.sheet)}
          ${previewObj.grantsOriginFeat ? renderNestedSubChoiceBox("feat:human-origin", comp, state.sheet) : ""}
          ${previewObj.grantsAnyFeat ? renderNestedSubChoiceBox("feat:species-any", comp, state.sheet) : ""}
        </div>`
          : ""
      }

      <div class="entries-container">${renderEntries(previewObj.entries)}</div>
    `;
  } else if (previewObj && !isSpecies) {
    const isChosen = state.character.backgroundId === previewObj.id;
    const anyCatToken = (previewObj.grantedFeats || []).find((fid) => fid.startsWith("anyfromcategory"));
    const reqFeatCat = anyCatToken ? (anyCatToken.split(":")[1] || "o").toLowerCase() : null;
    const featNames = (previewObj.grantedFeats || [])
      .map((fid) => {
        if (fid.startsWith("anyfromcategory")) {
          const catCode = (fid.split(":")[1] || "o").toLowerCase();
          return catCode === "ppact"
            ? "Elegir 1 Dote Planar Pact (D&D Beyond Drops)"
            : "Cualquier Dote de Origen a elección";
        }
        const res = resolveFeatRef(comp.feats, fid);
        if (res) {
          return `<button type="button" class="ref-link" data-ref-type="feat" data-ref-name="${escapeHtml(res.feat.name)}" data-ref-src="${escapeHtml(res.feat.source)}">${escapeHtml(res.feat.name + res.suffix)}</button>`;
        }
        return escapeHtml(fid);
      })
      .join(", ");

    const bgOriginFeatsOptions = reqFeatCat
      ? comp.feats
          .filter((f) => f.category.toLowerCase() === reqFeatCat)
          .map(
            (f) =>
              `<option value="${escapeHtml(f.id)}" ${state.character.bgBonusOriginFeatId === f.id ? "selected" : ""}>${escapeHtml(f.name)} (${f.source})</option>`
          )
          .join("")
      : "";

    detailHtml = `
      <div class="panel-header">
        <div>
          <h2 class="panel-title" style="font-size:20px;">${escapeHtml(previewObj.name)} ${renderSourceBadge(previewObj.source, previewObj.division)}</h2>
          <div style="font-size:12.5px;color:var(--text-muted);">
            ${previewObj.has2024Asi ? `Características sugeridas (2024): <strong>${(previewObj.allowedAbilities || []).map((a) => a.toUpperCase()).join(", ")}</strong> · ` : "Edición Clásica / Homebrew · "}
            Habilidades: <strong>${(previewObj.skills || []).join(", ") || "Ver rasgo"}</strong>
          </div>
        </div>
        <button type="button" class="btn ${isChosen ? "btn-gold" : "btn-crimson"}" id="btn-select-bg">
          ${isChosen ? "✓ Trasfondo Seleccionado" : `Elegir ${escapeHtml(previewObj.name)}`}
        </button>
      </div>

      <div class="panel-card" style="background:var(--bg-card);">
        <div class="filter-bar">
          ${featNames ? `<span class="pill pill-gold">Dote de Origen: ${featNames}</span>` : `<span class="pill">Rasgo de Trasfondo (${previewObj.division === "homebrew" ? "Homebrew" : "2014"})</span>`}
          <span class="pill">Competencias: ${(previewObj.skills || []).join(", ") || "Ver descripción"}</span>
          ${previewObj.tools?.length ? `<span class="pill">Herramientas: ${escapeHtml(previewObj.tools.join(", "))}</span>` : ""}
        </div>
        ${
          isChosen && reqFeatCat
            ? `<div style="margin-top:10px;">
                <label style="font-size:12px;color:var(--text-muted);">Elegir Dote (${reqFeatCat === "ppact" ? "Planar Pact" : "Origin"}) del Trasfondo:</label>
                <select id="sel-bg-origin-feat" class="input-select" style="max-width:340px;margin-top:4px;">${bgOriginFeatsOptions}</select>
              </div>`
            : ""
        }
        ${isChosen ? renderNestedSubChoiceBox("feat:bg-origin", comp, state.sheet) : ""}
      </div>

      <div class="entries-container">${renderEntries(previewObj.entries)}</div>
    `;
  }

  vp.innerHTML = `
    <div class="split-browser">
      <div class="browser-list-pane">
        <div class="browser-toolbar">
          <div class="toolbar-split">
            <button type="button" class="btn ${isSpecies ? "btn-crimson" : "btn-ghost"}" data-origin-mode="species">Especies (${comp.species.length})</button>
            <button type="button" class="btn ${!isSpecies ? "btn-crimson" : "btn-ghost"}" data-origin-mode="background">Trasfondos (${comp.backgrounds.length})</button>
          </div>
          ${renderDivisionFilterBar("origins", searchPool)}
          <input type="search" id="origin-search-input" class="input-search" placeholder="Filtrar ${isSpecies ? "especies" : "trasfondos"}..." value="${escapeHtml(state.originSearch)}" />
        </div>
        <div class="browser-list">${listHtml}</div>
      </div>
      <div class="browser-detail-pane">${detailHtml}</div>
    </div>
  `;

  vp.querySelectorAll("[data-origin-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.originMode = btn.dataset.originMode;
      state.originSearch = "";
      renderMainViewport();
    });
  });

  vp.querySelector("#origin-search-input")?.addEventListener("input", (e) => {
    state.originSearch = e.target.value;
    const caret = e.target.selectionStart;
    renderMainViewport();
    const inp = document.getElementById("origin-search-input");
    if (inp) {
      inp.focus();
      inp.setSelectionRange(caret, caret);
    }
  });

  vp.querySelectorAll("[data-preview-origin]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (isSpecies) state.previewSpeciesId = btn.dataset.previewOrigin;
      else state.previewBgId = btn.dataset.previewOrigin;
      renderMainViewport();
    });
  });

  vp.querySelector("#btn-select-species")?.addEventListener("click", () => {
    if (!previewObj) return;
    state.character.speciesId = previewObj.id;
    state.character.speciesSize = previewObj.sizes?.[0] || "M";
    state.character.speciesLineage = previewObj.lineages?.[0]?.name || "";
    state.character.speciesAncestry = previewObj.ancestryOptions?.[0] || "";
    showToast(`Especie seleccionada: ${previewObj.name}`);
    renderAll();
  });

  vp.querySelector("#btn-select-bg")?.addEventListener("click", () => {
    if (!previewObj) return;
    state.character.backgroundId = previewObj.id;
    const anyToken = (previewObj.grantedFeats || []).find((fid) => fid.startsWith("anyfromcategory"));
    if (anyToken) {
      const cat = (anyToken.split(":")[1] || "o").toLowerCase();
      const firstMatch = comp.feats.find((f) => f.category.toLowerCase() === cat);
      if (firstMatch) state.character.bgBonusOriginFeatId = firstMatch.id;
    }
    // Auto-assign +2/+1 to the first two allowed abilities of this background
    const allowed = previewObj.allowedAbilities || ["str", "con", "dex"];
    const nextBonuses = { str: 0, dex: 0, con: 0, int: 0, wis: 0, cha: 0 };
    if (allowed[0]) nextBonuses[allowed[0]] = 2;
    if (allowed[1]) nextBonuses[allowed[1]] = 1;
    state.character.bgAsiMode = "2-1";
    state.character.bgAsiBonuses = nextBonuses;
    showToast(`Trasfondo seleccionado: ${previewObj.name}`);
    renderAll();
  });

  vp.querySelector("#sel-species-size")?.addEventListener("change", (e) => {
    state.character.speciesSize = e.target.value;
    renderAll();
  });
  vp.querySelector("#sel-species-lineage")?.addEventListener("change", (e) => {
    state.character.speciesLineage = e.target.value;
    renderAll();
  });
  vp.querySelector("#sel-species-ancestry")?.addEventListener("change", (e) => {
    state.character.speciesAncestry = e.target.value;
    renderAll();
  });
  vp.querySelector("#sel-human-feat")?.addEventListener("change", (e) => {
    state.character.humanBonusOriginFeatId = e.target.value;
    renderAll();
  });
  vp.querySelector("#sel-species-any-feat")?.addEventListener("change", (e) => {
    state.character.speciesBonusFeatId = e.target.value;
    renderAll();
  });
  vp.querySelector("#sel-bg-origin-feat")?.addEventListener("change", (e) => {
    state.character.bgBonusOriginFeatId = e.target.value;
    renderAll();
  });
  vp.querySelectorAll("[data-toggle-lang]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const lang = btn.dataset.toggleLang;
      const set = new Set(state.character.languages || []);
      if (set.has(lang)) set.delete(lang);
      else set.add(lang);
      state.character.languages = [...set];
      renderAll();
    });
  });
}

// ============================================================================
// STEP 2: CLASS, LEVEL (1-20), SUBCLASS, FIGHTING STYLES, INVOCATIONS & SPECIALS
// ============================================================================
function renderClassStep(vp) {
  const comp = filteredCompendium();
  const sh = state.sheet;
  const q = state.classSearch.trim().toLowerCase();
  const searchPool = comp.classes.filter((c) => !q || c.name.toLowerCase().includes(q) || c.source.toLowerCase().includes(q));
  const classes = searchPool.filter((c) => matchesDivision(c, "class"));
  const previewCls =
    classes.find((c) => c.id === state.previewClassId) ||
    comp.classes.find((c) => c.id === state.previewClassId) ||
    sh.cls ||
    classes[0];
  const isChosen = previewCls && state.character.classId === previewCls.id;

  const listHtml = classes
    .map((c) => {
      const active = state.character.classId === c.id;
      const selected = previewCls?.id === c.id;
      const wmP = resolveWeaponMasteryProgression(c);
      const wmTag = wmP.byLevel[0] > 0 ? ` · 🗡️ Maestría (${wmP.byLevel[0]}+)` : "";
      return `
        <button type="button" class="list-row ${selected ? "selected" : ""}" data-preview-class="${escapeHtml(c.id)}">
          <div>
            <div class="list-row-title">${active ? "★ " : ""}${escapeHtml(c.name)}</div>
            <div class="list-row-sub">d${c.hd} · Salv: ${(c.savingThrows || []).map((s) => s.toUpperCase()).join(", ")}${wmTag} · ${c.subclasses.length} subclases</div>
          </div>
          ${renderSourceBadge(c.source, c.division)}
        </button>`;
    })
    .join("");

  let detailHtml = "";
  if (previewCls) {
    const lvl = state.character.level;
    const skillPool = previewCls.skillChoice?.from || SKILLS.map((s) => s.key);
    const skillCount = isChosen ? sh.reqClassSkills : (previewCls.skillChoice?.count || 2);

    const previewWmProg = resolveWeaponMasteryProgression(previewCls);
    const wmInfo = isChosen ? sh.weaponMasteryInfo : null;
    const maxMast = isChosen ? sh.maxMasteries : (previewWmProg.byLevel[lvl - 1] || 0);
    const masteryWeapons = isChosen ? (wmInfo?.eligibleWeapons || []) : [];

    // 1. Fighting Style section (for Fighter, Paladin, Ranger, Champion Fighter, etc.)
    let fightingStylesHtml = "";
    if (isChosen && (sh.fightingStyleInfo.unlocked.length > 0 || sh.fightingStyleInfo.upcoming.length > 0)) {
      const fsSlotsCards = sh.fightingStyleInfo.unlocked
        .map((fsSlot) => {
          const curFeatId = sh.fightingStyleSelections[fsSlot.slotKey] || "";
          const otherChosenIds = Object.entries(sh.fightingStyleSelections)
            .filter(([k, v]) => k !== fsSlot.slotKey && v)
            .map(([, v]) => v);
          const validFsFeats = comp.feats.filter((f) => fsSlot.categories.includes(f.category));
          const chosenFsObj = validFsFeats.find((f) => f.id === curFeatId) || null;

          return `
            <div style="padding:10px 12px;background:var(--bg-panel);border:1px solid var(--border-subtle);border-radius:8px;margin-bottom:8px;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                <div>
                  <strong style="color:var(--accent-gold);">${escapeHtml(fsSlot.title)}</strong>
                  <div style="font-size:11.5px;color:var(--text-muted);">
                    Estilos disponibles para tu clase: ${fsSlot.categories.join(", ")}
                  </div>
                </div>
                <select class="input-select" style="max-width:310px;" data-fs-slot="${escapeHtml(fsSlot.slotKey)}">
                  <option value="">-- Seleccionar Estilo de Pelea --</option>
                  ${validFsFeats
                    .map((f) => {
                      const alreadyTaken = !f.repeatable && otherChosenIds.includes(f.id);
                      return `<option value="${escapeHtml(f.id)}" ${curFeatId === f.id ? "selected" : ""} ${alreadyTaken ? "disabled" : ""}>${escapeHtml(f.name)} (${f.source})${alreadyTaken ? " [Ya elegido]" : ""}</option>`;
                    })
                    .join("")}
                </select>
              </div>
              ${
                chosenFsObj
                  ? `<div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border-subtle);font-size:12.5px;">
                      ${renderEntries(chosenFsObj.entries)}
                      ${renderNestedSubChoiceBox(`feat:${fsSlot.slotKey}`, comp, sh)}
                    </div>`
                  : ""
              }
            </div>`;
        })
        .join("");

      const upcomingNotes = sh.fightingStyleInfo.upcoming
        .map(
          (up) =>
            `<div style="font-size:12px;color:var(--text-muted);margin-top:4px;">🔒 <strong>${escapeHtml(up.title)}</strong> se desbloquea al alcanzar Nivel ${up.level}.</div>`
        )
        .join("");

      const filledFsCount = sh.fightingStyleInfo.unlocked.filter((s) => sh.fightingStyleSelections[s.slotKey]).length;
      fightingStylesHtml = `
        <div class="panel-card" style="background:var(--bg-card);border-color:rgba(212,168,83,0.4);">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
            <div style="font-weight:700;color:var(--accent-gold);">
              ⚔️ Estilos de Pelea de Clase (${filledFsCount}/${sh.fightingStyleInfo.unlocked.length} activos)
            </div>
          </div>
          ${fsSlotsCards}
          ${upcomingNotes}
        </div>`;
    }

    // 2. Cleric / Druid Orders & Rogue/Bard/Ranger/Wizard Expertise
    let specialOrdersAndExpertiseHtml = "";
    if (isChosen) {
      const ordersCards = (sh.specialMeta.orders || [])
        .map((ord) => {
          const curVal = state.character.classSpecialChoices?.[ord.key] || "";
          return `
            <div class="panel-card" style="background:var(--bg-card);">
              <div style="font-weight:700;color:var(--accent-gold);margin-bottom:8px;">✨ ${escapeHtml(ord.title)}</div>
              <div class="grid-2">
                ${ord.options
                  .map((opt) => {
                    const active = curVal === opt.id;
                    return `
                      <button type="button" class="list-row ${active ? "selected" : ""}" style="align-items:flex-start;flex-direction:column;" data-special-order="${escapeHtml(ord.key)}" data-special-val="${escapeHtml(opt.id)}">
                        <div class="list-row-title">${active ? "✓ " : ""}${escapeHtml(opt.name)}</div>
                        <div class="list-row-sub">${escapeHtml(opt.desc)}</div>
                      </button>`;
                  })
                  .join("")}
              </div>
            </div>`;
        })
        .join("");

      let expertiseCard = "";
      if (sh.specialMeta.expertiseMax > 0) {
        const eligibleSkills = SKILLS.filter(
          (sk) =>
            sh.proficientSkills.includes(sk.key) &&
            (!sh.specialMeta.expertisePool || sh.specialMeta.expertisePool.includes(sk.key))
        );
        expertiseCard = `
          <div class="panel-card" style="background:var(--bg-card);">
            <div style="font-weight:700;color:var(--accent-gold);margin-bottom:6px;">
              🎯 Pericia / Expertise (${sh.chosenClassExpertise.length}/${sh.specialMeta.expertiseMax} habilidades con doble competencia)
            </div>
            <div class="filter-bar">
              ${
                eligibleSkills.length > 0
                  ? eligibleSkills
                      .map((sk) => {
                        const isExp = sh.chosenClassExpertise.includes(sk.key);
                        return `<button type="button" class="btn btn-sm ${isExp ? "btn-crimson" : "btn-ghost"}" data-toggle-expertise="${escapeHtml(sk.key)}" data-max-exp="${sh.specialMeta.expertiseMax}">${escapeHtml(sk.name)}</button>`;
                      })
                      .join("")
                  : `<span style="font-size:12px;color:var(--text-muted);">Primero obtén competencia en alguna habilidad elegible.</span>`
              }
            </div>
          </div>`;
      }

      specialOrdersAndExpertiseHtml = ordersCards + expertiseCard;
    }

    // 3. Optional Feature Groups (Warlock Eldritch Invocations, Sorcerer Metamagic, Battle Master Maneuvers, Arcane Shots)
    let optGroupsHtml = "";
    if (isChosen && sh.optionalFeatureGroups?.length > 0) {
      const originFeatsList = comp.feats.filter((f) => f.category === "O");

      optGroupsHtml = sh.optionalFeatureGroups
        .map((grp) => {
          if (!grp.unlocked) {
            return `
              <div class="panel-card" style="background:var(--bg-card);">
                <div style="font-weight:700;color:var(--accent-gold);">${escapeHtml(grp.title)}</div>
                <div style="font-size:12.5px;color:var(--text-muted);margin-top:4px;">
                  🔒 Se desbloquea en <strong>Nivel ${grp.unlockLevel}</strong> (${escapeHtml(grp.progressionSummary)}).
                </div>
              </div>`;
          }

          const gKey = grp.groupKey;
          const oSearch = (state.optSearchByGroup[gKey] || "").trim().toLowerCase();
          const pool = comp.optionalFeatures.filter(
            (o) =>
              o.featureTypes.some((ft) => grp.featureTypes.includes(ft)) &&
              (!oSearch || o.name.toLowerCase().includes(oSearch) || o.prerequisiteText.toLowerCase().includes(oSearch))
          );

          const previewId = state.previewOptByGroup[gKey] || grp.selectedIds[0] || pool[0]?.id || "";
          const previewOpt = comp.optionalFeatures.find((o) => o.id === previewId) || pool[0];
          const selectedCount = grp.selectedIds.length;
          const countForOpt = (oid) => grp.selectedIds.filter((x) => x === oid).length;

          let actionBtnHtml = "";
          if (previewOpt) {
            const copiesTaken = countForOpt(previewOpt.id);
            const prereqChk = checkOptionalFeaturePrereqs(previewOpt, lvl, grp.selectedIds);

            if (copiesTaken > 0 && !previewOpt.repeatable) {
              actionBtnHtml = `<button type="button" class="btn btn-gold" data-opt-remove="${escapeHtml(previewOpt.id)}" data-opt-group="${escapeHtml(gKey)}">✓ Activa (Quitar)</button>`;
            } else if (copiesTaken > 0 && previewOpt.repeatable) {
              actionBtnHtml = `
                <div style="display:flex;gap:6px;">
                  <button type="button" class="btn btn-danger btn-sm" data-opt-remove="${escapeHtml(previewOpt.id)}" data-opt-group="${escapeHtml(gKey)}">- Quitar (${copiesTaken})</button>
                  <button type="button" class="btn btn-crimson btn-sm" data-opt-add="${escapeHtml(previewOpt.id)}" data-opt-group="${escapeHtml(gKey)}" data-opt-max="${grp.maxCount}" ${selectedCount >= grp.maxCount ? "disabled" : ""}>+ Repetir</button>
                </div>`;
            } else if (!prereqChk.ok) {
              actionBtnHtml = `<button type="button" class="btn btn-ghost" disabled>🔒 ${escapeHtml(prereqChk.reason)}</button>`;
            } else if (selectedCount >= grp.maxCount) {
              actionBtnHtml = `<button type="button" class="btn btn-ghost" disabled>Límite alcanzado (${selectedCount}/${grp.maxCount})</button>`;
            } else {
              actionBtnHtml = `<button type="button" class="btn btn-crimson" data-opt-add="${escapeHtml(previewOpt.id)}" data-opt-group="${escapeHtml(gKey)}" data-opt-max="${grp.maxCount}">+ Elegir (${selectedCount}/${grp.maxCount})</button>`;
            }
          }

          // Extra Origin Feat selectors if Warlock selected "Lessons of the First Ones"
          let lessonsSelectorsHtml = "";
          if (gKey === "EI" && sh.lessonsCount > 0) {
            lessonsSelectorsHtml = `
              <div style="margin-top:10px;padding:10px 12px;background:var(--bg-panel);border:1px solid var(--accent-gold);border-radius:8px;">
                <div style="font-weight:700;color:var(--accent-gold);margin-bottom:6px;">
                  📜 Lessons of the First Ones — Elige Dote(s) de Origen (${sh.lessonsCount})
                </div>
                <div class="grid-2">
                  ${Array.from({ length: sh.lessonsCount }, (_, idx) => {
                    const curLessonFeat = state.character.invocationOriginFeats?.[idx] || "skilled|xphb";
                    return `
                      <div>
                        <label style="font-size:11.5px;color:var(--text-muted);">Dote de Origen #${idx + 1}:</label>
                        <select class="input-select" data-lesson-idx="${idx}">
                          ${originFeatsList
                            .map(
                              (of) =>
                                `<option value="${escapeHtml(of.id)}" ${curLessonFeat === of.id ? "selected" : ""}>${escapeHtml(of.name)} (${of.source})</option>`
                            )
                            .join("")}
                        </select>
                        ${renderNestedSubChoiceBox(`feat:lessons-${idx}`, comp, sh)}
                      </div>`;
                  }).join("")}
                </div>
              </div>`;
          }

          // Nested sub-options for active Optional Features in this group (e.g. Pact of the Tome: 3 Cantrips + 2 Lv1 Rituals!)
          const activeGroupOptBoxes = sh.activeOptionalFeatures
            .filter((ao) => ao.groupKey === gKey)
            .map((ao) => renderNestedSubChoiceBox(ao.scopeKey, comp, sh))
            .filter(Boolean)
            .join("");

          return `
            <div class="panel-card" style="background:var(--bg-card);border-color:rgba(200,50,60,0.45);">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
                <div>
                  <div style="font-weight:700;font-size:15px;color:var(--accent-gold);">
                    🔮 ${escapeHtml(grp.title)} — <span style="color:#fff;">${selectedCount} / ${grp.maxCount}</span> elegidas (Nivel ${lvl})
                  </div>
                  <div style="font-size:11.5px;color:var(--text-muted);">Límite por nivel: ${escapeHtml(grp.progressionSummary)}</div>
                </div>
                <div class="filter-bar">
                  ${grp.selectedObjects
                    .map(
                      (so) =>
                        `<span class="pill pill-crimson">${escapeHtml(so.name)} <button type="button" style="background:none;border:none;color:#fff;cursor:pointer;padding:0 2px;" data-opt-remove="${escapeHtml(so.id)}" data-opt-group="${escapeHtml(gKey)}" title="Quitar">&times;</button></span>`
                    )
                    .join("")}
                </div>
              </div>

              <div class="split-browser split-browser--nested">
                <div class="browser-list-pane">
                  <div class="browser-toolbar">
                    ${renderDivisionFilterBar("opt", pool)}
                    <input type="search" class="input-search" data-opt-search="${escapeHtml(gKey)}" placeholder="Buscar opción..." value="${escapeHtml(state.optSearchByGroup[gKey] || "")}" />
                  </div>
                  <div class="browser-list">
                    ${pool
                      .filter((opt) => matchesDivision(opt, "opt"))
                      .map((opt) => {
                        const taken = countForOpt(opt.id);
                        const chk = checkOptionalFeaturePrereqs(opt, lvl, grp.selectedIds);
                        return `
                          <button type="button" class="list-row ${previewOpt?.id === opt.id ? "selected" : ""}" style="${!chk.ok && !taken ? "opacity:0.55;" : ""}" data-opt-preview="${escapeHtml(opt.id)}" data-opt-group="${escapeHtml(gKey)}">
                            <div>
                              <div class="list-row-title">${taken > 0 ? `★ ${taken > 1 ? `(${taken}x) ` : ""}` : !chk.ok ? "🔒 " : ""}${escapeHtml(opt.name)}</div>
                              <div class="list-row-sub">${escapeHtml(opt.prerequisiteText || "Nivel 1+ · Sin prerrequisito")}</div>
                            </div>
                            ${renderSourceBadge(opt.source, opt.division)}
                          </button>`;
                      })
                      .join("")}
                  </div>
                </div>

                <div class="browser-detail-pane">
                  ${
                    previewOpt
                      ? `
                    <div class="panel-header">
                      <div>
                        <h4 class="panel-title" style="font-size:17px;">${escapeHtml(previewOpt.name)} ${renderSourceBadge(previewOpt.source, previewOpt.division)}</h4>
                        <div style="font-size:12px;color:var(--text-muted);">
                          ${escapeHtml(previewOpt.prerequisiteText || "Disponible desde Nivel 1")}
                          ${previewOpt.repeatable ? " · <strong>Repetible</strong>" : ""}
                        </div>
                      </div>
                      ${actionBtnHtml}
                    </div>
                    ${renderEntries(previewOpt.entries)}`
                      : ""
                  }
                </div>
              </div>
              ${activeGroupOptBoxes}
              ${lessonsSelectorsHtml}
            </div>`;
        })
        .join("");
    }

    const featuresTimeline = [];
    for (let lv = 1; lv <= (isChosen ? lvl : 20); lv++) {
      const fList = previewCls.featuresByLevel?.[String(lv)] || [];
      for (const f of fList) {
        if (isChosen && f.gainSubclassFeature && sh.subclass) {
          const scFeats = (sh.subclass.features || []).filter((sf) => sf.level === lv);
          for (const sf of scFeats) {
            featuresTimeline.push(`
              <div class="panel-card" style="border-left:3px solid var(--accent-crimson);">
                <div class="panel-header" style="margin-bottom:6px;">
                  <strong style="color:#ff9aa2;">Nivel ${lv} · ${escapeHtml(sf.name)} (${escapeHtml(sh.subclass.shortName)})</strong>
                  ${renderSourceBadge(sf.source, sf.division)}
                </div>
                ${renderEntries(sf.entries)}
              </div>`);
          }
        } else {
          featuresTimeline.push(`
            <div class="panel-card">
              <div class="panel-header" style="margin-bottom:6px;">
                <strong style="color:var(--accent-gold);">Nivel ${lv} · ${escapeHtml(f.name)}</strong>
                ${renderSourceBadge(f.source, f.division)}
              </div>
              ${renderEntries(f.entries)}
            </div>`);
        }
      }
    }

    detailHtml = `
      <div class="panel-header">
        <div>
          <h2 class="panel-title" style="font-size:21px;">${escapeHtml(previewCls.name)} ${renderSourceBadge(previewCls.source, previewCls.division)}</h2>
          <div style="font-size:12.5px;color:var(--text-muted);">
            Dado de Golpe: <strong>d${previewCls.hd}</strong> · Tiradas de Salvación: <strong>${(previewCls.savingThrows || []).map((s) => s.toUpperCase()).join(", ")}</strong> ·
            Armaduras: ${(previewCls.armorProficiencies || []).join(", ") || "Ninguna"}
          </div>
        </div>
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
          <label style="font-size:12px;color:var(--text-muted);">Nivel:</label>
          <select id="sel-char-level" class="input-select" style="width:95px;">
            ${Array.from({ length: 20 }, (_, i) => i + 1)
              .map((n) => `<option value="${n}" ${lvl === n ? "selected" : ""}>Nv. ${n}</option>`)
              .join("")}
          </select>
          <button type="button" class="btn ${isChosen ? "btn-gold" : "btn-crimson"}" id="btn-select-class">
            ${isChosen ? "✓ Clase Activa" : `Elegir ${escapeHtml(previewCls.name)}`}
          </button>
        </div>
      </div>

      ${
        isChosen
          ? `
        <div class="grid-2">
          <!-- Subclass Selector -->
          <div class="panel-card" style="background:var(--bg-card);">
            <div style="font-weight:700;color:var(--accent-gold);margin-bottom:6px;">
              ${escapeHtml(previewCls.subclassTitle || "Subclase")} (Se desbloquea en Nv. ${previewCls.subclassLevel})
            </div>
            ${
              lvl >= previewCls.subclassLevel
                ? `
              <select id="sel-subclass" class="input-select">
                <option value="">-- Seleccionar ${escapeHtml(previewCls.subclassTitle || "Subclase")} --</option>
                ${previewCls.subclasses
                  .map((sc) => {
                    const divTag = getEntityDivision(sc) === "homebrew" ? "HB" : getEntityDivision(sc);
                    return `<option value="${escapeHtml(sc.id)}" ${state.character.subclassId === sc.id ? "selected" : ""}>[${divTag}] ${escapeHtml(sc.name)} (${sc.source})</option>`;
                  })
                  .join("")}
              </select>`
                : `<div style="font-size:12.5px;color:var(--text-muted);">Sube a Nivel ${previewCls.subclassLevel} o superior para elegir subclase (${previewCls.subclasses.length} disponibles).</div>`
            }
          </div>

          <!-- Class Skills -->
          <div class="panel-card" style="background:var(--bg-card);">
            <div style="font-weight:700;color:var(--accent-gold);margin-bottom:6px;">
              Habilidades de Clase (${Math.min(skillCount, (state.character.classSkillChoices || []).length)}/${skillCount})
            </div>
            <div class="filter-bar">
              ${skillPool
                .map((skKey) => {
                  const skObj = SKILLS.find((s) => s.key === skKey.toLowerCase());
                  const chosen = (state.character.classSkillChoices || []).slice(0, skillCount).includes(skKey.toLowerCase());
                  return `<button type="button" class="btn btn-sm ${chosen ? "btn-gold" : "btn-ghost"}" data-toggle-cls-skill="${escapeHtml(skKey.toLowerCase())}" data-max-skills="${skillCount}">${escapeHtml(skObj?.name || skKey)}</button>`;
                })
                .join("")}
            </div>
          </div>
        </div>

        ${fightingStylesHtml}
        ${renderWeaponMasteryMenuHtml(comp, sh, lvl, maxMast, wmInfo, masteryWeapons)}
        ${specialOrdersAndExpertiseHtml}
        ${optGroupsHtml}
      `
          : ""
      }

      <h3 style="color:var(--accent-gold);margin:14px 0 10px;">Rasgos de ${escapeHtml(previewCls.name)} ${isChosen ? `(Niveles 1–${lvl})` : "(Niveles 1–20)"}</h3>
      ${featuresTimeline.join("")}
    `;
  }

  vp.innerHTML = `
    <div class="split-browser">
      <div class="browser-list-pane">
        <div class="browser-toolbar">
          ${renderDivisionFilterBar("class", searchPool)}
          <input type="search" id="class-search-input" class="input-search" placeholder="Filtrar clases (2024, 2014, Homebrew)..." value="${escapeHtml(state.classSearch)}" />
        </div>
        <div class="browser-list">${listHtml}</div>
      </div>
      <div class="browser-detail-pane">${detailHtml}</div>
    </div>
  `;

  vp.querySelector("#class-search-input")?.addEventListener("input", (e) => {
    state.classSearch = e.target.value;
    renderMainViewport();
  });
  vp.querySelectorAll("[data-preview-class]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewClassId = btn.dataset.previewClass;
      renderMainViewport();
    });
  });
  vp.querySelector("#sel-char-level")?.addEventListener("change", (e) => {
    state.character.level = Number(e.target.value);
    renderAll();
  });
  vp.querySelector("#btn-select-class")?.addEventListener("click", () => {
    if (!previewCls) return;
    state.character.classId = previewCls.id;
    state.character.subclassId = "";
    state.character.classSkillChoices = (previewCls.skillChoice?.from || []).slice(0, previewCls.skillChoice?.count || 2);
    state.character.expertiseSkills = [];
    state.character.weaponMasteries = [];
    state.wmMenuOpen = true;
    state.wmPropFilter = "ALL";
    state.wmSearch = "";
    state.character.fightingStyleSlots = {};
    state.character.optionalFeaturesByGroup = {};
    state.character.invocationOriginFeats = [];
    state.character.classSpecialChoices = {
      divineOrder: "",
      blessedStrikes: "",
      primalOrder: "",
      elementalFury: "",
    };
    // If initial untouched Fighter armor ("init-1") is still equipped and new class lacks Heavy armor proficiency, unequip it so unarmored AC calculates naturally
    const hasHeavyProf = (previewCls.armorProficiencies || []).some((a) => a.toLowerCase().includes("heavy"));
    if (!hasHeavyProf && Array.isArray(state.character.inventory)) {
      for (const inv of state.character.inventory) {
        if (inv.uid === "init-1" && inv.itemId === "chain mail|xphb") {
          inv.equipped = false;
        }
      }
    }
    showToast(`Clase seleccionada: ${previewCls.name}`);
    renderAll();
  });
  vp.querySelector("#sel-subclass")?.addEventListener("change", (e) => {
    state.character.subclassId = e.target.value;
    renderAll();
  });
  vp.querySelectorAll("[data-toggle-cls-skill]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sk = btn.dataset.toggleClsSkill;
      const max = Number(btn.dataset.maxSkills || 2);
      const cur = [...(state.character.classSkillChoices || [])].slice(0, max);
      const idx = cur.indexOf(sk);
      if (idx >= 0) cur.splice(idx, 1);
      else if (cur.length < max) cur.push(sk);
      else {
        cur.shift();
        cur.push(sk);
      }
      state.character.classSkillChoices = cur;
      renderAll();
    });
  });
  vp.querySelectorAll("[data-fs-slot]").forEach((sel) => {
    sel.addEventListener("change", () => {
      state.character.fightingStyleSlots = {
        ...(state.character.fightingStyleSlots || {}),
        [sel.dataset.fsSlot]: sel.value,
      };
      renderAll();
    });
  });
  vp.querySelectorAll("[data-special-order]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.character.classSpecialChoices = {
        ...(state.character.classSpecialChoices || {}),
        [btn.dataset.specialOrder]: btn.dataset.specialVal,
      };
      renderAll();
    });
  });
  vp.querySelectorAll("[data-toggle-expertise]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sk = btn.dataset.toggleExpertise;
      const max = Number(btn.dataset.maxExp || 2);
      const cur = [...(state.character.expertiseSkills || [])];
      const idx = cur.indexOf(sk);
      if (idx >= 0) cur.splice(idx, 1);
      else if (cur.length < max) cur.push(sk);
      else {
        cur.shift();
        cur.push(sk);
      }
      state.character.expertiseSkills = cur;
      renderAll();
    });
  });
  vp.querySelectorAll("[data-opt-search]").forEach((inp) => {
    inp.addEventListener("input", (e) => {
      const gKey = inp.dataset.optSearch;
      state.optSearchByGroup[gKey] = e.target.value;
      const caret = e.target.selectionStart;
      renderMainViewport();
      const nextInp = document.querySelector(`[data-opt-search="${gKey}"]`);
      if (nextInp) {
        nextInp.focus();
        nextInp.setSelectionRange(caret, caret);
      }
    });
  });
  vp.querySelectorAll("[data-opt-preview]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewOptByGroup[btn.dataset.optGroup] = btn.dataset.optPreview;
      renderMainViewport();
    });
  });
  vp.querySelectorAll("[data-opt-add]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const gKey = btn.dataset.optGroup;
      const oid = btn.dataset.optAdd;
      const max = Number(btn.dataset.optMax || 1);
      const map = { ...(state.character.optionalFeaturesByGroup || {}) };
      const cur = [...(map[gKey] || [])];
      if (cur.length >= max) {
        showToast(`Límite de ${max} alcanzado para este nivel`);
        return;
      }
      cur.push(oid);
      map[gKey] = cur;
      state.character.optionalFeaturesByGroup = map;
      renderAll();
    });
  });
  vp.querySelectorAll("[data-opt-remove]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const gKey = btn.dataset.optGroup;
      const oid = btn.dataset.optRemove;
      const map = { ...(state.character.optionalFeaturesByGroup || {}) };
      const cur = [...(map[gKey] || [])];
      const idx = cur.lastIndexOf(oid);
      if (idx >= 0) cur.splice(idx, 1);
      map[gKey] = cur;
      state.character.optionalFeaturesByGroup = map;
      renderAll();
    });
  });
  vp.querySelectorAll("[data-lesson-idx]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const idx = Number(sel.dataset.lessonIdx);
      const arr = [...(state.character.invocationOriginFeats || [])];
      arr[idx] = sel.value;
      state.character.invocationOriginFeats = arr;
      renderAll();
    });
  });
  vp.querySelector("#weapon-mastery-details")?.addEventListener("toggle", (e) => {
    state.wmMenuOpen = e.currentTarget.open;
  });
  vp.querySelectorAll("[data-wm-slot-idx]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const idx = Number(sel.dataset.wmSlotIdx);
      const max = Number(sel.dataset.maxMast || 2);
      const val = sel.value;
      const cur = Array.from({ length: max }, (_, i) => (state.sheet?.activeMasteries || [])[i] || "");
      cur[idx] = val;
      state.character.weaponMasteries = cur.filter(Boolean);
      renderAll();
    });
  });
  vp.querySelectorAll("[data-wm-remove]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const target = btn.dataset.wmRemove;
      state.character.weaponMasteries = (state.sheet?.activeMasteries || []).filter((w) => w !== target);
      renderAll();
    });
  });
  vp.querySelectorAll("[data-wm-prop-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.wmPropFilter = btn.dataset.wmPropFilter;
      renderMainViewport();
    });
  });
  vp.querySelector("#wm-search-input")?.addEventListener("input", (e) => {
    state.wmSearch = e.target.value;
    const caret = e.target.selectionStart;
    renderMainViewport();
    const nextInp = document.getElementById("wm-search-input");
    if (nextInp) {
      nextInp.focus();
      nextInp.setSelectionRange(caret, caret);
    }
  });
  vp.querySelectorAll("[data-toggle-mastery]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const wName = btn.dataset.toggleMastery;
      const max = Number(btn.dataset.maxMast || 2);
      const cur = [...(state.sheet?.activeMasteries || [])];
      const idx = cur.indexOf(wName);
      if (idx >= 0) cur.splice(idx, 1);
      else if (cur.length < max) cur.push(wName);
      else {
        cur.shift();
        cur.push(wName);
      }
      state.character.weaponMasteries = cur;
      renderAll();
    });
  });
}

function renderWeaponMasteryMenuHtml(comp, sh, lvl, maxMast, wmInfo, masteryWeapons) {
  if (!maxMast || maxMast <= 0) return "";

  const masteriesDict = comp.weaponMasteries || {};
  const activeList = sh.activeMasteries || [];
  const progParts = [];
  if (wmInfo?.progressionSummary) progParts.push(`Progresión de Clase: ${wmInfo.progressionSummary}`);
  if (wmInfo?.bonusCount > 0) progParts.push(`+${wmInfo.bonusCount} por Dote Weapon Master`);
  if (wmInfo?.restrictionNote) progParts.push(wmInfo.restrictionNote);

  // Group eligible weapons for clean <optgroup> dropdowns
  const groups = [
    { label: "Armas Simples — Cuerpo a Cuerpo", items: masteryWeapons.filter((w) => (w.weaponCategory || "simple") === "simple" && !w.isRanged) },
    { label: "Armas Simples — A Distancia", items: masteryWeapons.filter((w) => (w.weaponCategory || "simple") === "simple" && w.isRanged) },
    { label: "Armas Marciales — Cuerpo a Cuerpo", items: masteryWeapons.filter((w) => w.weaponCategory === "martial" && !w.isRanged) },
    { label: "Armas Marciales — A Distancia", items: masteryWeapons.filter((w) => w.weaponCategory === "martial" && w.isRanged) },
  ].filter((g) => g.items.length > 0);

  const slotCardsHtml = Array.from({ length: maxMast }, (_, idx) => {
    const curWeaponName = activeList[idx] || "";
    const curWeaponObj = curWeaponName ? masteryWeapons.find((w) => w.name === curWeaponName) : null;
    const curPropName = curWeaponObj?.mastery?.[0] || "";
    const curPropEntry = curPropName ? masteriesDict[curPropName] : null;

    const optGroupsHtml = groups
      .map(
        (g) => `
        <optgroup label="${escapeHtml(g.label)}">
          ${g.items
            .map((w) => {
              const mProp = w.mastery?.[0] || "";
              const takenElsewhere = activeList.some((aw, aIdx) => aIdx !== idx && aw === w.name);
              const dmgTxt = `${w.dmg1 || "1d4"} ${w.dmgType || ""}`.trim();
              return `<option value="${escapeHtml(w.name)}" ${curWeaponName === w.name ? "selected" : ""} ${takenElsewhere ? "disabled" : ""}>${escapeHtml(w.name)} — ${escapeHtml(dmgTxt)} · Maestría: ${escapeHtml(mProp)}${takenElsewhere ? " [Ya elegida]" : ""}</option>`;
            })
            .join("")}
        </optgroup>`
      )
      .join("");

    return `
      <div style="padding:10px 12px;background:var(--bg-panel);border:1px solid ${curWeaponObj ? "rgba(212,168,83,0.45)" : "var(--border-subtle)"};border-radius:8px;display:flex;flex-direction:column;gap:6px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <label style="font-size:12px;font-weight:700;color:var(--accent-gold);">
            Ranura de Maestría #${idx + 1}
          </label>
          ${
            curPropName
              ? `<span class="pill pill-crimson" style="font-size:11px;">${escapeHtml(curPropName)}</span>`
              : `<span style="font-size:11px;color:var(--text-muted);">Sin asignar</span>`
          }
        </div>
        <select class="input-select" data-wm-slot-idx="${idx}" data-max-mast="${maxMast}">
          <option value="">-- Seleccionar Arma y Maestría --</option>
          ${optGroupsHtml}
        </select>
        ${
          curWeaponObj
            ? `<div style="font-size:11.5px;color:var(--text-muted);padding-top:4px;border-top:1px solid rgba(255,255,255,0.06);">
                <div><strong style="color:var(--text-main);">${escapeHtml(curWeaponObj.name)}</strong>: ${escapeHtml(curWeaponObj.dmg1 || "")} ${escapeHtml(curWeaponObj.dmgType || "")}${(curWeaponObj.properties || []).length ? ` · ${escapeHtml(curWeaponObj.properties.join(", "))}` : ""}</div>
                ${
                  curPropEntry?.entries
                    ? `<div style="margin-top:4px;color:#d6dceb;"><strong style="color:var(--accent-gold);">${escapeHtml(curPropName)}:</strong> ${escapeHtml(stripTagsPlain(JSON.stringify(curPropEntry.entries)).replace(/^\["|"\]$/g, "").replace(/","/g, " "))}</div>`
                    : ""
                }
              </div>`
            : ""
        }
      </div>`;
  }).join("");

  const availableProps = [...new Set(masteryWeapons.map((w) => w.mastery?.[0]).filter(Boolean))].sort();
  const wq = (state.wmSearch || "").trim().toLowerCase();
  const quickWeapons = masteryWeapons.filter((w) => {
    const mp = w.mastery?.[0] || "";
    if (state.wmPropFilter !== "ALL" && mp !== state.wmPropFilter) return false;
    if (wq && !w.name.toLowerCase().includes(wq) && !mp.toLowerCase().includes(wq)) return false;
    return true;
  });

  const activePillsHtml = activeList
    .map((wName) => {
      const wObj = masteryWeapons.find((x) => x.name === wName);
      const mp = wObj?.mastery?.[0] || "";
      return `<span class="pill pill-crimson">${escapeHtml(wName)}${mp ? ` (${escapeHtml(mp)})` : ""} <button type="button" style="background:none;border:none;color:#fff;cursor:pointer;padding:0 2px;" data-wm-remove="${escapeHtml(wName)}" title="Quitar maestría">&times;</button></span>`;
    })
    .join("");

  return `
    <details id="weapon-mastery-details" class="panel-card" ${state.wmMenuOpen ? "open" : ""} style="background:var(--bg-card);border-color:rgba(212,168,83,0.45);">
      <summary style="cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <div>
          <div style="font-weight:700;font-size:15px;color:var(--accent-gold);">
            🗡️ Menú de Maestrías de Armas (Weapon Mastery) — <span style="color:#fff;">${activeList.length} / ${maxMast}</span> seleccionadas (Nivel ${lvl})
          </div>
          <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px;">
            ${escapeHtml(progParts.join(" · "))}
          </div>
        </div>
        <div class="filter-bar" style="margin:0;">
          ${activePillsHtml || `<span class="pill" style="font-size:11.5px;">Desplegado · Elige ${maxMast} armas</span>`}
        </div>
      </summary>

      <div style="margin-top:12px;padding-top:12px;border-top:1px solid var(--border-subtle);">
        <div class="grid-2" style="margin-bottom:12px;">
          ${slotCardsHtml}
        </div>

        <div style="background:var(--bg-panel);padding:10px 12px;border-radius:8px;border:1px solid var(--border-subtle);">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
            <div style="font-size:12px;font-weight:600;color:var(--text-muted);">
              Selector rápido por propiedad de Maestría (${quickWeapons.length} armas elegibles):
            </div>
            <input type="search" id="wm-search-input" class="input-search" style="max-width:240px;padding:4px 8px;font-size:12px;" placeholder="Buscar arma o propiedad..." value="${escapeHtml(state.wmSearch || "")}" />
          </div>
          <div class="filter-bar" style="margin-bottom:8px;">
            <button type="button" class="btn btn-sm ${state.wmPropFilter === "ALL" ? "btn-gold" : "btn-ghost"}" data-wm-prop-filter="ALL">Todas</button>
            ${availableProps
              .map(
                (p) =>
                  `<button type="button" class="btn btn-sm ${state.wmPropFilter === p ? "btn-gold" : "btn-ghost"}" data-wm-prop-filter="${escapeHtml(p)}">${escapeHtml(p)}</button>`
              )
              .join("")}
          </div>
          <div class="filter-bar">
            ${quickWeapons
              .map((w) => {
                const activeM = activeList.includes(w.name);
                const mName = w.mastery?.[0] || "";
                return `<button type="button" class="btn btn-sm ${activeM ? "btn-crimson" : "btn-ghost"}" data-toggle-mastery="${escapeHtml(w.name)}" data-max-mast="${maxMast}" title="${escapeHtml(w.dmg1 || "")} ${escapeHtml(w.dmgType || "")} · Maestría: ${escapeHtml(mName)}">${activeM ? "✓ " : ""}${escapeHtml(w.name)} <span style="opacity:0.78;">(${escapeHtml(mName)})</span></button>`;
              })
              .join("")}
          </div>
        </div>
      </div>
    </details>`;
}

// ============================================================================
// STEP 3: ABILITY SCORES & FEATS (2024 Origin, General, Fighting Style, Epic Boon)
// ============================================================================
function renderAbilitiesStep(vp) {
  const comp = filteredCompendium();
  const sh = state.sheet;
  const method = state.character.abilityMethod || "standard";
  const pbSpent = calcPointBuySpent(state.character.baseAbilities);
  const allowedBgAbs = state.character.bgAsiFreeUnlock
    ? ABILITIES.map((a) => a.key)
    : sh.background?.allowedAbilities || ABILITIES.map((a) => a.key);

  const hasRacial2014 = Boolean(sh.species?.racialAsi?.summary);
  const useRacial2014 = hasRacial2014 && state.character.asiOriginMode === "racial2014";

  const cardsHtml = ABILITIES.map((ab) => {
    const k = ab.key;
    const b = sh.breakdown[k];
    const canBg = allowedBgAbs.includes(k);
    const curBgBonus = Number(state.character.bgAsiBonuses?.[k] || 0);
    const fixedRacial = Number(sh.species?.racialAsi?.fixed?.[k] || 0);
    const choiceRacial = Number(state.character.racialAsiChoices?.[k] || 0);

    let baseControl = "";
    if (method === "standard") {
      baseControl = `
        <select class="input-select" data-std-ab="${k}">
          ${STANDARD_ARRAY.map((v) => `<option value="${v}" ${b.base === v ? "selected" : ""}>Base: ${v}</option>`).join("")}
        </select>`;
    } else if (method === "pointbuy") {
      baseControl = `
        <div style="display:flex;align-items:center;justify-content:center;gap:6px;">
          <button type="button" class="btn btn-sm btn-ghost" data-pb-delta="-1" data-pb-ab="${k}">-</button>
          <span style="font-weight:700;">${b.base}</span>
          <button type="button" class="btn btn-sm btn-ghost" data-pb-delta="1" data-pb-ab="${k}">+</button>
        </div>`;
    } else {
      baseControl = `<input type="number" min="3" max="20" class="input-text" style="text-align:center;" data-manual-ab="${k}" value="${b.base}" />`;
    }

    const originBonusHtml = useRacial2014
      ? `<div style="margin-top:4px;">
          ${fixedRacial !== 0 ? `<span style="color:var(--accent-gold);font-weight:700;">Especie: ${fixedRacial > 0 ? `+${fixedRacial}` : fixedRacial}</span>` : ""}
          ${
            sh.species?.racialAsi?.choices?.length
              ? `<select class="input-select" style="margin-top:4px;padding:3px 6px;font-size:12px;" data-racial-choice="${k}">
                  <option value="0" ${choiceRacial === 0 ? "selected" : ""}>Extra +0</option>
                  <option value="1" ${choiceRacial === 1 ? "selected" : ""}>Extra +1</option>
                  <option value="2" ${choiceRacial === 2 ? "selected" : ""}>Extra +2</option>
                </select>`
              : fixedRacial === 0
              ? `<span style="opacity:0.45;">+0</span>`
              : ""
          }
        </div>`
      : canBg
      ? `<select class="input-select" style="margin-top:4px;padding:3px 6px;font-size:12px;" data-bg-bonus="${k}">
          <option value="0" ${curBgBonus === 0 ? "selected" : ""}>+0</option>
          <option value="1" ${curBgBonus === 1 ? "selected" : ""}>+1</option>
          ${state.character.bgAsiMode === "2-1" ? `<option value="2" ${curBgBonus === 2 ? "selected" : ""}>+2</option>` : ""}
        </select>`
      : `<div style="margin-top:4px;opacity:0.45;">No elegible (+0)</div>`;

    return `
      <div class="ability-card">
        <div style="font-weight:700;color:var(--text-muted);font-size:12px;">${ab.name.toUpperCase()}</div>
        <div class="ability-card-total">${b.total}</div>
        <div class="ability-card-mod">${formatMod(b.mod)}</div>
        <div style="margin-bottom:8px;">${baseControl}</div>
        <div style="font-size:11.5px;color:var(--text-muted);border-top:1px solid var(--border-subtle);padding-top:6px;">
          ${useRacial2014 ? "Especie (2014):" : "Trasfondo:"}
          ${originBonusHtml}
        </div>
        ${b.asiFeatBonus > 0 ? `<div style="margin-top:4px;font-size:11px;color:var(--accent-gold);">Dotes/ASI: +${b.asiFeatBonus}</div>` : ""}
      </div>`;
  }).join("");

  // Progression ASI / Feat Slots
  const slotsHtml = sh.slotDefs.length
    ? sh.slotDefs
        .map((sdef) => {
          const cur = state.character.featSlots?.[sdef.slotKey] || {
            mode: sdef.allowAsi2 ? "feat" : "feat",
            featId: "",
            asi: {},
          };
          const chosenFeat = cur.featId ? comp.feats.find((f) => f.id === cur.featId) : null;

          let featAsiSelector = "";
          if (cur.mode === "feat" && chosenFeat && chosenFeat.asiOptions?.length > 0) {
            const curPicked = Object.keys(cur.asi || {}).find((ak) => cur.asi[ak] > 0) || "";
            featAsiSelector = `
              <div style="margin-top:8px;display:flex;align-items:center;gap:8px;">
                <span style="font-size:12px;color:var(--accent-gold);">+${chosenFeat.asiAmount || 1} de la Dote:</span>
                <select class="input-select" style="width:150px;" data-feat-asi-slot="${escapeHtml(sdef.slotKey)}" data-feat-asi-amt="${chosenFeat.asiAmount || 1}">
                  <option value="">-- Elegir --</option>
                  ${chosenFeat.asiOptions
                    .map((ak) => `<option value="${ak}" ${curPicked === ak ? "selected" : ""}>${ak.toUpperCase()} +${chosenFeat.asiAmount || 1}</option>`)
                    .join("")}
                </select>
              </div>`;
          }

          return `
            <div class="panel-card" style="background:var(--bg-card);margin-bottom:10px;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                <div>
                  <strong style="color:var(--accent-gold);">${escapeHtml(sdef.title)}</strong>
                  <div style="font-size:12px;color:var(--text-muted);">
                    Categorías permitidas: ${sdef.categories.join(", ")}
                  </div>
                </div>
                <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
                  ${
                    sdef.allowAsi2
                      ? `<button type="button" class="btn btn-sm ${cur.mode === "asi" ? "btn-gold" : "btn-ghost"}" data-slot-mode="asi" data-slot-key="${escapeHtml(sdef.slotKey)}">+2 Característica</button>`
                      : ""
                  }
                  <button type="button" class="btn btn-sm ${cur.mode === "feat" ? "btn-crimson" : "btn-ghost"}" data-open-feat-browser="${escapeHtml(sdef.slotKey)}">
                    ${chosenFeat ? `Dote: ${escapeHtml(chosenFeat.name)}` : "Elegir Dote en Catálogo ↓"}
                  </button>
                </div>
              </div>
              ${
                cur.mode === "asi"
                  ? `
                <div class="filter-bar" style="margin-top:10px;">
                  ${ABILITIES.map((ab) => {
                    const v = Number(cur.asi?.[ab.key] || 0);
                    return `
                      <label style="font-size:12px;display:flex;align-items:center;gap:4px;">
                        ${ab.short}:
                        <select class="input-select" style="width:66px;padding:3px;" data-asi-slot="${escapeHtml(sdef.slotKey)}" data-asi-ab="${ab.key}">
                          <option value="0" ${v === 0 ? "selected" : ""}>+0</option>
                          <option value="1" ${v === 1 ? "selected" : ""}>+1</option>
                          <option value="2" ${v === 2 ? "selected" : ""}>+2</option>
                        </select>
                      </label>`;
                  }).join("")}
                </div>`
                  : featAsiSelector + (chosenFeat ? renderNestedSubChoiceBox(`feat:${sdef.slotKey}`, comp, sh) : "")
              }
            </div>`;
        })
        .join("")
    : `<div style="color:var(--text-muted);font-size:13px;">Sube a Nivel 4+ para desbloquear ranuras de Mejora de Característica / Dote General (los Estilos de Pelea de Clase se eligen en la pestaña <strong>2. Clase y Nivel</strong>).</div>`;

  // Full 5e.tools Feat Browser at bottom
  const fq = state.featSearch.trim().toLowerCase();
  const targetSlotObj = sh.slotDefs.find((s) => s.slotKey === state.activeFeatSlotTarget);
  const featSearchPool = comp.feats.filter((f) => {
    if (targetSlotObj && !targetSlotObj.categories.includes(f.category)) return false;
    if (!targetSlotObj && state.featCategoryFilter !== "ALL" && !f.category.startsWith(state.featCategoryFilter)) return false;
    if (fq && !f.name.toLowerCase().includes(fq) && !f.categoryLabel.toLowerCase().includes(fq) && !f.source.toLowerCase().includes(fq)) return false;
    return true;
  });
  const filteredFeats = featSearchPool.filter((f) => matchesDivision(f, "feats"));

  const previewFeat =
    filteredFeats.find((f) => f.id === state.previewFeatId) ||
    comp.feats.find((f) => f.id === state.previewFeatId) ||
    filteredFeats[0] ||
    comp.feats[0];

  vp.innerHTML = `
    <div class="panel-card">
      <div class="panel-header">
        <div>
          <h2 class="panel-title">Puntuaciones de Característica (2024 · 2014 · Homebrew)</h2>
          <div style="font-size:12px;color:var(--text-muted);">
            ${
              useRacial2014
                ? `Aplicando Bono Racial Clásico 2014 de <strong>${escapeHtml(sh.species?.name || "")}</strong> (${escapeHtml(sh.species?.racialAsi?.summary || "")}).`
                : `Mejoras iniciales (+2/+1 o +1/+1/+1) desde <strong>Trasfondo (${escapeHtml(sh.background?.name || "Ninguno")})</strong> / Regla Flexible Tasha.`
            }
          </div>
        </div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          <select id="sel-ab-method" class="input-select" style="width:185px;">
            <option value="standard" ${method === "standard" ? "selected" : ""}>Standard Array (15,14,13,12,10,8)</option>
            <option value="pointbuy" ${method === "pointbuy" ? "selected" : ""}>Compra de Puntos (${pbSpent}/27 pts)</option>
            <option value="manual" ${method === "manual" ? "selected" : ""}>Dados 4d6 / Manual</option>
          </select>
          ${method === "manual" ? `<button type="button" class="btn btn-gold btn-sm" id="btn-roll-4d6">🎲 Tirar 4d6</button>` : ""}
          ${
            hasRacial2014
              ? `<select id="sel-asi-origin" class="input-select" style="width:195px;">
                  <option value="bg2024" ${!useRacial2014 ? "selected" : ""}>Origen 2024 / Tasha (+2/+1)</option>
                  <option value="racial2014" ${useRacial2014 ? "selected" : ""}>Racial 2014 (${escapeHtml(sh.species.racialAsi.summary)})</option>
                </select>`
              : ""
          }
          ${
            !useRacial2014
              ? `<select id="sel-bg-mode" class="input-select" style="width:130px;">
                  <option value="2-1" ${state.character.bgAsiMode === "2-1" ? "selected" : ""}>Modo +2 / +1</option>
                  <option value="1-1-1" ${state.character.bgAsiMode === "1-1-1" ? "selected" : ""}>Modo +1 / +1 / +1</option>
                </select>
                <label style="font-size:12px;display:flex;align-items:center;gap:4px;cursor:pointer;">
                  <input type="checkbox" id="chk-free-bg" ${state.character.bgAsiFreeUnlock ? "checked" : ""} /> Libre
                </label>`
              : ""
          }
        </div>
      </div>
      <div class="abilities-row">${cardsHtml}</div>
    </div>

    <div class="panel-card">
      <div class="panel-header">
        <h3 class="panel-title">Progresión de Dotes y Mejoras de Característica</h3>
        <button type="button" class="btn btn-ghost btn-sm" id="btn-target-bonus-feat">+ Añadir Dote Extra / Campaña</button>
      </div>
      ${slotsHtml}
      ${
        (state.character.bonusFeatIds || []).length > 0
          ? `<div style="margin-top:8px;">
              <strong style="font-size:12px;color:var(--text-muted);">Dotes Adicionales:</strong>
              <div style="display:grid;gap:8px;margin-top:6px;">
                ${state.character.bonusFeatIds
                  .map((fid) => {
                    const f = comp.feats.find((x) => x.id === fid);
                    const bAsiObj = state.character.bonusFeatAsi?.[fid] || {};
                    const curBonusAb = Object.keys(bAsiObj).find((ak) => bAsiObj[ak] > 0) || "";
                    const asiSelHtml =
                      f?.asiOptions?.length > 0
                        ? `<select class="input-select" style="width:135px;padding:3px 7px;font-size:12px;" data-bonus-feat-asi="${escapeHtml(fid)}" data-bonus-feat-amt="${f.asiAmount || 1}">
                            <option value="">-- +${f.asiAmount || 1} Caract. --</option>
                            ${f.asiOptions
                              .map((ak) => `<option value="${ak}" ${curBonusAb === ak ? "selected" : ""}>${ak.toUpperCase()} +${f.asiAmount || 1}</option>`)
                              .join("")}
                          </select>`
                        : "";
                    return `
                      <div style="padding:8px 12px;background:var(--bg-card);border:1px solid var(--border-subtle);border-radius:8px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                          <span class="pill pill-gold" style="font-size:12.5px;">${escapeHtml(f?.name || fid)}</span>
                          <div style="display:flex;align-items:center;gap:8px;">
                            ${asiSelHtml}
                            <button type="button" class="btn btn-danger btn-sm" data-rm-bonus-feat="${escapeHtml(fid)}">Quitar</button>
                          </div>
                        </div>
                        ${renderNestedSubChoiceBox(`feat:bonus-${fid}`, comp, sh)}
                      </div>`;
                  })
                  .join("")}
              </div>
            </div>`
          : ""
      }
    </div>

    <div class="panel-card">
      <div class="panel-header">
        <h3 class="panel-title">
          Catálogo de Dotes (${filteredFeats.length})
          ${targetSlotObj ? ` — Seleccionando para: <span style="color:#fff;">${escapeHtml(targetSlotObj.title)}</span>` : ""}
        </h3>
        ${targetSlotObj ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-clear-slot-filter">Ver todas las categorías</button>` : ""}
      </div>

      <div class="split-browser split-browser--catalog">
        <div class="browser-list-pane">
          <div class="browser-toolbar">
            ${renderDivisionFilterBar("feats", featSearchPool)}
            <input type="search" id="feat-search-input" class="input-search" placeholder="Buscar dote (Alert, War Caster, Sharpshooter, Boon...)" value="${escapeHtml(state.featSearch)}" />
            ${
              !targetSlotObj
                ? `
              <select id="sel-feat-cat" class="input-select">
                <option value="ALL" ${state.featCategoryFilter === "ALL" ? "selected" : ""}>Todas las Categorías (${comp.feats.length})</option>
                <option value="O" ${state.featCategoryFilter === "O" ? "selected" : ""}>Dotes de Origen (Origin)</option>
                <option value="PPact" ${state.featCategoryFilter === "PPact" ? "selected" : ""}>Pactos Planares (D&amp;D Beyond Drops)</option>
                <option value="G" ${state.featCategoryFilter === "G" ? "selected" : ""}>Dotes Generales (2024 / 2014 / Homebrew)</option>
                <option value="FS" ${state.featCategoryFilter === "FS" ? "selected" : ""}>Estilos de Combate (Fighting Style)</option>
                <option value="EB" ${state.featCategoryFilter === "EB" ? "selected" : ""}>Dones Épicos (Epic Boon Nv 19+)</option>
                <option value="D" ${state.featCategoryFilter === "D" ? "selected" : ""}>Marcas de Dragón / Dones Oscuros</option>
              </select>`
                : ""
            }
          </div>
          <div class="browser-list">
            ${filteredFeats
              .map(
                (f) => `
              <button type="button" class="list-row ${previewFeat?.id === f.id ? "selected" : ""}" data-preview-feat="${escapeHtml(f.id)}">
                <div>
                  <div class="list-row-title">${escapeHtml(f.name)}</div>
                  <div class="list-row-sub">${escapeHtml(f.categoryLabel)}${f.prerequisiteText ? ` · ${escapeHtml(f.prerequisiteText)}` : ""}</div>
                </div>
                ${renderSourceBadge(f.source, f.division)}
              </button>`
              )
              .join("")}
          </div>
        </div>
        <div class="browser-detail-pane">
          ${
            previewFeat
              ? `
            <div class="panel-header">
              <div>
                <h3 class="panel-title" style="font-size:18px;">${escapeHtml(previewFeat.name)} ${renderSourceBadge(previewFeat.source, previewFeat.division)}</h3>
                <div style="font-size:12px;color:var(--text-muted);">
                  Categoría: <strong>${escapeHtml(previewFeat.categoryLabel)}</strong>
                  ${previewFeat.prerequisiteText ? ` · Requisito: <strong>${escapeHtml(previewFeat.prerequisiteText)}</strong>` : ""}
                </div>
              </div>
              <button type="button" class="btn btn-crimson" id="btn-assign-feat">
                ${targetSlotObj ? `Asignar a ${escapeHtml(targetSlotObj.title)}` : "+ Añadir como Dote Adicional"}
              </button>
            </div>
            ${renderEntries(previewFeat.entries)}`
              : ""
          }
        </div>
      </div>
    </div>
  `;

  vp.querySelector("#sel-ab-method")?.addEventListener("change", (e) => {
    state.character.abilityMethod = e.target.value;
    if (e.target.value === "pointbuy") {
      for (const ab of ABILITIES) {
        state.character.baseAbilities[ab.key] = Math.max(8, Math.min(15, state.character.baseAbilities[ab.key]));
      }
    }
    renderAll();
  });

  vp.querySelector("#btn-roll-4d6")?.addEventListener("click", () => {
    const rollOne = () => {
      const d = Array.from({ length: 4 }, () => Math.floor(Math.random() * 6) + 1).sort((a, b) => a - b);
      return d[1] + d[2] + d[3];
    };
    for (const ab of ABILITIES) {
      state.character.baseAbilities[ab.key] = rollOne();
    }
    showToast("¡Tiradas 4d6 (descartando el menor) generadas!");
    renderAll();
  });

  vp.querySelector("#sel-asi-origin")?.addEventListener("change", (e) => {
    state.character.asiOriginMode = e.target.value;
    renderAll();
  });

  vp.querySelectorAll("[data-racial-choice]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const k = sel.dataset.racialChoice;
      state.character.racialAsiChoices = {
        ...(state.character.racialAsiChoices || {}),
        [k]: Number(sel.value || 0),
      };
      renderAll();
    });
  });

  vp.querySelector("#sel-bg-mode")?.addEventListener("change", (e) => {
    state.character.bgAsiMode = e.target.value;
    state.character.bgAsiBonuses = { str: 0, dex: 0, con: 0, int: 0, wis: 0, cha: 0 };
    renderAll();
  });

  vp.querySelector("#chk-free-bg")?.addEventListener("change", (e) => {
    state.character.bgAsiFreeUnlock = e.target.checked;
    renderAll();
  });

  vp.querySelectorAll("[data-std-ab]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const k = sel.dataset.stdAb;
      const newVal = Number(sel.value);
      // Swap if another ability already had newVal
      const otherKey = ABILITIES.map((a) => a.key).find(
        (ak) => ak !== k && state.character.baseAbilities[ak] === newVal
      );
      if (otherKey) {
        state.character.baseAbilities[otherKey] = state.character.baseAbilities[k];
      }
      state.character.baseAbilities[k] = newVal;
      renderAll();
    });
  });

  vp.querySelectorAll("[data-pb-delta]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.dataset.pbAb;
      const delta = Number(btn.dataset.pbDelta);
      const cur = state.character.baseAbilities[k];
      const next = cur + delta;
      if (next < 8 || next > 15) return;
      const testObj = { ...state.character.baseAbilities, [k]: next };
      if (calcPointBuySpent(testObj) > 27 && delta > 0) {
        showToast("Has alcanzado el límite de 27 puntos");
        return;
      }
      state.character.baseAbilities[k] = next;
      renderAll();
    });
  });

  vp.querySelectorAll("[data-manual-ab]").forEach((inp) => {
    inp.addEventListener("change", () => {
      state.character.baseAbilities[inp.dataset.manualAb] = Math.max(3, Math.min(20, Number(inp.value || 10)));
      renderAll();
    });
  });

  vp.querySelectorAll("[data-bg-bonus]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const k = sel.dataset.bgBonus;
      const val = Number(sel.value);
      const next = { ...(state.character.bgAsiBonuses || {}), [k]: val };
      const sum = Object.values(next).reduce((a, b) => a + Number(b || 0), 0);
      if (sum > 3) {
        showToast("El Trasfondo otorga un máximo total de +3 puntos");
        renderAll();
        return;
      }
      state.character.bgAsiBonuses = next;
      renderAll();
    });
  });

  vp.querySelectorAll("[data-slot-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sk = btn.dataset.slotKey;
      state.character.featSlots[sk] = { mode: "asi", featId: "", asi: {} };
      renderAll();
    });
  });

  vp.querySelectorAll("[data-asi-slot]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const sk = sel.dataset.asiSlot;
      const ab = sel.dataset.asiAb;
      const curSlot = state.character.featSlots[sk] || { mode: "asi", asi: {} };
      const nextAsi = { ...(curSlot.asi || {}), [ab]: Number(sel.value) };
      const sum = Object.values(nextAsi).reduce((a, b) => a + Number(b || 0), 0);
      if (sum > 2) {
        showToast("Cada Mejora de Característica suma un máximo de +2 en total");
        renderAll();
        return;
      }
      state.character.featSlots[sk] = { mode: "asi", featId: "", asi: nextAsi };
      renderAll();
    });
  });

  vp.querySelectorAll("[data-feat-asi-slot]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const sk = sel.dataset.featAsiSlot;
      const amt = Number(sel.dataset.featAsiAmt || 1);
      const ab = sel.value;
      if (!state.character.featSlots[sk]) return;
      state.character.featSlots[sk].asi = ab ? { [ab]: amt } : {};
      renderAll();
    });
  });

  vp.querySelectorAll("[data-open-feat-browser]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeFeatSlotTarget = btn.dataset.openFeatBrowser;
      renderMainViewport();
    });
  });

  vp.querySelector("#btn-target-bonus-feat")?.addEventListener("click", () => {
    state.activeFeatSlotTarget = null;
    renderMainViewport();
  });

  vp.querySelector("#btn-clear-slot-filter")?.addEventListener("click", () => {
    state.activeFeatSlotTarget = null;
    renderMainViewport();
  });

  vp.querySelector("#feat-search-input")?.addEventListener("input", (e) => {
    state.featSearch = e.target.value;
    const caret = e.target.selectionStart;
    renderMainViewport();
    const inp = document.getElementById("feat-search-input");
    if (inp) {
      inp.focus();
      inp.setSelectionRange(caret, caret);
    }
  });

  vp.querySelector("#sel-feat-cat")?.addEventListener("change", (e) => {
    state.featCategoryFilter = e.target.value;
    renderMainViewport();
  });

  vp.querySelectorAll("[data-preview-feat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewFeatId = btn.dataset.previewFeat;
      renderMainViewport();
    });
  });

  vp.querySelector("#btn-assign-feat")?.addEventListener("click", () => {
    if (!previewFeat) return;
    const pickBestDefaultAb = (opts) => {
      if (!opts || !opts.length) return "";
      return [...opts].sort(
        (a, b) => (state.sheet?.scores?.[b] || 10) - (state.sheet?.scores?.[a] || 10)
      )[0];
    };
    const defaultAb = pickBestDefaultAb(previewFeat.asiOptions);
    if (state.activeFeatSlotTarget) {
      state.character.featSlots[state.activeFeatSlotTarget] = {
        mode: "feat",
        featId: previewFeat.id,
        asi: defaultAb ? { [defaultAb]: previewFeat.asiAmount || 1 } : {},
      };
      showToast(`Dote "${previewFeat.name}" asignada`);
    } else {
      const set = new Set(state.character.bonusFeatIds || []);
      set.add(previewFeat.id);
      state.character.bonusFeatIds = [...set];
      if (!state.character.bonusFeatAsi) state.character.bonusFeatAsi = {};
      if (defaultAb && !state.character.bonusFeatAsi[previewFeat.id]) {
        state.character.bonusFeatAsi[previewFeat.id] = { [defaultAb]: previewFeat.asiAmount || 1 };
      }
      showToast(`Dote adicional "${previewFeat.name}" añadida`);
    }
    renderAll();
  });

  vp.querySelectorAll("[data-bonus-feat-asi]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const fid = sel.dataset.bonusFeatAsi;
      const amt = Number(sel.dataset.bonusFeatAmt || 1);
      if (!state.character.bonusFeatAsi) state.character.bonusFeatAsi = {};
      state.character.bonusFeatAsi[fid] = sel.value ? { [sel.value]: amt } : {};
      renderAll();
    });
  });

  vp.querySelectorAll("[data-rm-bonus-feat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const fid = btn.dataset.rmBonusFeat;
      state.character.bonusFeatIds = (state.character.bonusFeatIds || []).filter((x) => x !== fid);
      if (state.character.bonusFeatAsi) delete state.character.bonusFeatAsi[fid];
      renderAll();
    });
  });
}

// ============================================================================
// STEP 4: SPELLS (2024 Spell Browser & Prepared Spells Manager)
// ============================================================================
function renderSpellsStep(vp) {
  const comp = filteredCompendium();
  const sh = state.sheet;
  const sc = sh.spellcasting;
  const q = state.spellSearch.trim().toLowerCase();

  const spellSearchPool = comp.spells.filter((sp) => {
    if (state.spellClassOnly && sc?.spellListClass) {
      if (!(sp.classes || []).includes(sc.spellListClass)) return false;
    }
    if (state.spellLevelFilter !== "ALL" && sp.level !== Number(state.spellLevelFilter)) return false;
    if (q && !sp.name.toLowerCase().includes(q) && !sp.school.toLowerCase().includes(q) && !sp.source.toLowerCase().includes(q)) return false;
    return true;
  });
  const spells = spellSearchPool.filter((sp) => matchesDivision(sp, "spells"));

  const previewSp =
    spells.find((s) => s.id === state.previewSpellId) ||
    comp.spells.find((s) => s.id === state.previewSpellId) ||
    spells[0] ||
    comp.spells[0];

  const activeSpellIdSet = new Set(comp.spells.map((s) => s.id));
  const cantripSet = new Set((state.character.selectedCantripIds || []).filter((id) => activeSpellIdSet.has(id)));
  const prepSet = new Set((state.character.preparedSpellIds || []).filter((id) => activeSpellIdSet.has(id)));

  const slotsSummary = sc
    ? sc.pact
      ? `<span class="pill pill-crimson">Magia del Pacto: ${sc.pact.slots} espacios de Nv. ${sc.pact.level}</span>`
      : (sc.slots || [])
          .map((cnt, i) => (cnt > 0 ? `<span class="pill">Nv.${i + 1}: <strong>${cnt}</strong></span>` : ""))
          .join("")
    : `<span class="pill">Tu clase/subclase actual no tiene progresión de espacios de conjuro (aún puedes elegir conjuros de Dotes como Iniciado en la Magia o Linajes).</span>`;

  vp.innerHTML = `
    <div class="panel-card" style="margin-bottom:12px;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <div class="filter-bar">
          ${
            sc
              ? `
            <span class="pill pill-gold">Caract.: ${sc.abilityShort}</span>
            <span class="pill pill-gold">CD Salvación: ${sc.saveDc}</span>
            <span class="pill pill-gold">Ataque Mágico: ${sc.attackBonus}</span>
            <span class="pill">Trucos de Clase: <strong>${cantripSet.size}/${sc.maxCantrips}</strong></span>
            <span class="pill">Preparados de Clase: <strong>${prepSet.size}/${sc.maxPrepared}</strong></span>`
              : ""
          }
          ${slotsSummary}
        </div>
      </div>
      ${
        sh.grantedSpells?.length > 0
          ? `<div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border-subtle);font-size:12px;">
              <strong style="color:var(--accent-gold);">Conjuros Adicionales (Pactos, Linaje, Subclase y Dotes — no consumen límite):</strong>
              <div class="filter-bar" style="margin-top:5px;">
                ${sh.grantedSpells
                  .map(
                    (gs) =>
                      `<button type="button" class="ref-link" data-ref-type="spell" data-ref-name="${escapeHtml(gs.spell.name)}" data-ref-src="${escapeHtml(gs.spell.source)}">${escapeHtml(gs.spell.name)} <span style="opacity:0.75;">[${escapeHtml(gs.sourceLabel)}]</span></button>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }
    </div>

    <div class="split-browser split-browser--spells">
      <div class="browser-list-pane">
        <div class="browser-toolbar">
          ${renderDivisionFilterBar("spells", spellSearchPool)}
          <input type="search" id="spell-search-input" class="input-search" placeholder="Buscar conjuro (Fireball, Silvery Barbs, Shield...)" value="${escapeHtml(state.spellSearch)}" />
          <div class="toolbar-split">
            <select id="sel-spell-lvl" class="input-select">
              <option value="ALL" ${state.spellLevelFilter === "ALL" ? "selected" : ""}>Todos los Niveles</option>
              <option value="0" ${state.spellLevelFilter === "0" ? "selected" : ""}>Trucos (Cantrips)</option>
              ${Array.from({ length: 9 }, (_, i) => i + 1)
                .map((lv) => `<option value="${lv}" ${state.spellLevelFilter === String(lv) ? "selected" : ""}>Nivel ${lv}</option>`)
                .join("")}
            </select>
            <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer;">
              <input type="checkbox" id="chk-spell-class-only" ${state.spellClassOnly ? "checked" : ""} />
              Solo lista ${escapeHtml(sc?.spellListClass || "Clase")}
            </label>
          </div>
        </div>
        <div class="browser-list">
          ${spells
            .map((sp) => {
              const isChosen = sp.level === 0 ? cantripSet.has(sp.id) : prepSet.has(sp.id);
              return `
                <button type="button" class="list-row ${previewSp?.id === sp.id ? "selected" : ""}" data-preview-spell="${escapeHtml(sp.id)}">
                  <div>
                    <div class="list-row-title">${isChosen ? "✦ " : ""}${escapeHtml(sp.name)}</div>
                    <div class="list-row-sub">${sp.level === 0 ? "Truco" : `Nv. ${sp.level}`} · ${escapeHtml(sp.school)} ${sp.concentration ? "· (C)" : ""} ${sp.ritual ? "· (R)" : ""}</div>
                  </div>
                  ${renderSourceBadge(sp.source, sp.division)}
                </button>`;
            })
            .join("")}
        </div>
      </div>

      <div class="browser-detail-pane">
        ${
          previewSp
            ? `
          <div class="panel-header">
            <div>
              <h2 class="panel-title" style="font-size:20px;">${escapeHtml(previewSp.name)} ${renderSourceBadge(previewSp.source, previewSp.division)}</h2>
              <div style="font-size:12.5px;color:var(--text-muted);">
                ${previewSp.level === 0 ? `Truco de ${escapeHtml(previewSp.school)}` : `Conjuro de Nivel ${previewSp.level} (${escapeHtml(previewSp.school)})`}
                ${previewSp.ritual ? " · Ritual" : ""}
              </div>
            </div>
            <button type="button" class="btn ${(previewSp.level === 0 ? cantripSet.has(previewSp.id) : prepSet.has(previewSp.id)) ? "btn-gold" : "btn-crimson"}" id="btn-toggle-spell">
              ${
                previewSp.level === 0
                  ? cantripSet.has(previewSp.id)
                    ? "✓ Truco Conocido (Quitar)"
                    : "+ Aprender Truco"
                  : prepSet.has(previewSp.id)
                  ? "✓ Conjuro Preparado (Quitar)"
                  : "+ Preparar Conjuro"
              }
            </button>
          </div>

          <div class="panel-card" style="background:var(--bg-card);">
            <div class="grid-2" style="font-size:12.5px;">
              <div><strong>Tiempo de Lanzamiento:</strong> ${escapeHtml(previewSp.time)}</div>
              <div><strong>Alcance:</strong> ${escapeHtml(previewSp.range)}</div>
              <div><strong>Componentes:</strong> ${escapeHtml(previewSp.components)}</div>
              <div><strong>Duración:</strong> ${escapeHtml(previewSp.duration)}</div>
            </div>
            <div style="margin-top:6px;font-size:12px;color:var(--text-muted);">
              <strong>Listas de Clase 2024:</strong> ${(previewSp.classes || []).join(", ") || "Especial"}
            </div>
          </div>

          <div class="entries-container">
            ${renderEntries(previewSp.entries)}
            ${previewSp.entriesHigherLevel?.length ? renderEntries(previewSp.entriesHigherLevel) : ""}
          </div>`
            : ""
        }
      </div>
    </div>
  `;

  vp.querySelector("#spell-search-input")?.addEventListener("input", (e) => {
    state.spellSearch = e.target.value;
    const caret = e.target.selectionStart;
    renderMainViewport();
    const inp = document.getElementById("spell-search-input");
    if (inp) {
      inp.focus();
      inp.setSelectionRange(caret, caret);
    }
  });
  vp.querySelector("#sel-spell-lvl")?.addEventListener("change", (e) => {
    state.spellLevelFilter = e.target.value;
    renderMainViewport();
  });
  vp.querySelector("#chk-spell-class-only")?.addEventListener("change", (e) => {
    state.spellClassOnly = e.target.checked;
    renderMainViewport();
  });
  vp.querySelectorAll("[data-preview-spell]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewSpellId = btn.dataset.previewSpell;
      renderMainViewport();
    });
  });
  vp.querySelector("#btn-toggle-spell")?.addEventListener("click", () => {
    if (!previewSp) return;
    if (previewSp.level === 0) {
      const s = new Set(state.character.selectedCantripIds || []);
      if (s.has(previewSp.id)) s.delete(previewSp.id);
      else s.add(previewSp.id);
      state.character.selectedCantripIds = [...s];
    } else {
      const s = new Set(state.character.preparedSpellIds || []);
      if (s.has(previewSp.id)) s.delete(previewSp.id);
      else s.add(previewSp.id);
      state.character.preparedSpellIds = [...s];
    }
    renderAll();
  });
}

// ============================================================================
// STEP 5: EQUIPMENT, STARTING PACKS, WEAPONS, ARMOR & MAGIC ITEMS
// ============================================================================
function renderEquipmentStep(vp) {
  const comp = filteredCompendium();
  const sh = state.sheet;
  const q = state.itemSearch.trim().toLowerCase();

  const itemSearchPool = comp.items.filter((it) => {
    if (state.itemCategoryFilter !== "ALL" && it.category !== state.itemCategoryFilter) return false;
    if (state.itemRarityFilter === "MUNDANE" && it.isMagic) return false;
    if (state.itemRarityFilter === "MAGIC" && !it.isMagic) return false;
    if (
      state.itemRarityFilter !== "ALL" &&
      state.itemRarityFilter !== "MUNDANE" &&
      state.itemRarityFilter !== "MAGIC" &&
      it.rarity !== state.itemRarityFilter
    ) {
      return false;
    }
    if (q && !it.name.toLowerCase().includes(q) && !(it.mastery || []).join(" ").toLowerCase().includes(q) && !it.source.toLowerCase().includes(q)) {
      return false;
    }
    return true;
  });
  const items = itemSearchPool.filter((it) => matchesDivision(it, "items"));

  const previewIt =
    items.find((x) => x.id === state.previewItemId) ||
    comp.items.find((x) => x.id === state.previewItemId) ||
    items[0] ||
    comp.items[0];

  // Starting equipment packs from Class
  const classPacks = sh.cls?.startingEquipment?.defaultData?.[0] || {};
  const classPackBtns = Object.keys(classPacks)
    .map(
      (packKey) =>
        `<button type="button" class="btn btn-sm btn-gold" data-apply-cls-pack="${escapeHtml(packKey)}">+ Aplicar Equipo Clase Opción ${escapeHtml(packKey)}</button>`
    )
    .join("");

  const invRows = sh.inventory.length
    ? sh.inventory
        .map(
          (inv) => `
        <tr>
          <td>
            <strong>${escapeHtml(inv.item.name)}</strong>
            ${renderSourceBadge(inv.item.source, inv.item.division)}
            ${inv.item.isMagic ? `<span class="pill pill-gold" style="font-size:10px;">${escapeHtml(inv.item.rarity)}</span>` : ""}
          </td>
          <td>${escapeHtml(inv.item.category)}</td>
          <td>
            <input type="number" min="1" max="999" value="${inv.qty}" class="input-text" style="width:60px;padding:3px 6px;" data-inv-qty="${escapeHtml(inv.uid)}" />
          </td>
          <td>
            <input type="checkbox" data-inv-equip="${escapeHtml(inv.uid)}" ${inv.equipped ? "checked" : ""} />
          </td>
          <td>
            ${
              inv.item.reqAttune
                ? `<input type="checkbox" data-inv-attune="${escapeHtml(inv.uid)}" ${inv.attuned ? "checked" : ""} />`
                : "—"
            }
          </td>
          <td>${inv.totalWeight} lb</td>
          <td>
            <button type="button" class="btn btn-danger btn-sm" data-inv-rm="${escapeHtml(inv.uid)}">&times;</button>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);">Tu inventario está vacío. Aplica un paquete inicial o añade objetos del catálogo inferior.</td></tr>`;

  const masteryInfoHtml =
    previewIt?.mastery?.length && comp.weaponMasteries?.[previewIt.mastery[0]]
      ? `<div class="entry-inset">
          <div class="entry-inset-title">Maestría de Arma: ${escapeHtml(previewIt.mastery[0])}</div>
          ${renderEntries(comp.weaponMasteries[previewIt.mastery[0]].entries)}
        </div>`
      : "";

  vp.innerHTML = `
    <div class="panel-card">
      <div class="panel-header">
        <div>
          <h2 class="panel-title">Inventario, Equipo Inicial y Monedas</h2>
          <div style="font-size:12px;color:var(--text-muted);">
            Carga: <strong>${sh.totalWeight} / ${sh.carryCapacity} lb</strong> · Sintonización (Attunement): <strong>${sh.attunedCount}/3</strong>
          </div>
        </div>
        <div class="filter-bar">
          ${classPackBtns}
          <button type="button" class="btn btn-ghost btn-sm" id="btn-bg-50gp">+50 GP (Trasfondo)</button>
        </div>
      </div>

      ${sh.cls?.startingEquipment?.entries ? `<div style="font-size:12.5px;margin-bottom:10px;color:var(--text-muted);">${renderEntries(sh.cls.startingEquipment.entries)}</div>` : ""}

      <div style="display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap;">
        ${["cp", "sp", "ep", "gp", "pp"]
          .map(
            (coin) => `
          <label style="display:flex;align-items:center;gap:5px;font-size:12px;font-weight:700;color:var(--accent-gold);">
            ${coin.toUpperCase()}:
            <input type="number" min="0" class="input-text" style="width:78px;padding:4px 7px;" data-coin="${coin}" value="${state.character.coins?.[coin] ?? 0}" />
          </label>`
          )
          .join("")}
      </div>

      <div class="entry-table-wrap">
        <table class="entry-table">
          <thead>
            <tr>
              <th>Objeto</th>
              <th>Tipo</th>
              <th>Cant.</th>
              <th>Equipado</th>
              <th>Sintonizado</th>
              <th>Peso</th>
              <th></th>
            </tr>
          </thead>
          <tbody>${invRows}</tbody>
        </table>
      </div>
    </div>

    <div class="panel-card">
      <div class="panel-header">
        <h3 class="panel-title">Catálogo 5e.tools de Armas, Armaduras y Objetos Mágicos (${items.length})</h3>
      </div>

      <div class="split-browser split-browser--catalog">
        <div class="browser-list-pane">
          <div class="browser-toolbar">
            ${renderDivisionFilterBar("items", itemSearchPool)}
            <input type="search" id="item-search-input" class="input-search" placeholder="Buscar objeto, arma o maestría (Longsword, Plate, Bag of Holding...)" value="${escapeHtml(state.itemSearch)}" />
            <div class="toolbar-split">
              <select id="sel-item-cat" class="input-select">
                <option value="ALL" ${state.itemCategoryFilter === "ALL" ? "selected" : ""}>Todas las Categorías</option>
                <option value="Weapon" ${state.itemCategoryFilter === "Weapon" ? "selected" : ""}>Armas (Weapons)</option>
                <option value="Armor" ${state.itemCategoryFilter === "Armor" ? "selected" : ""}>Armaduras (Armor)</option>
                <option value="Shield" ${state.itemCategoryFilter === "Shield" ? "selected" : ""}>Escudos (Shields)</option>
                <option value="Wondrous Item" ${state.itemCategoryFilter === "Wondrous Item" ? "selected" : ""}>Objetos Maravillosos</option>
                <option value="Potion" ${state.itemCategoryFilter === "Potion" ? "selected" : ""}>Pociones</option>
                <option value="Ring" ${state.itemCategoryFilter === "Ring" ? "selected" : ""}>Anillos</option>
                <option value="Arcane Focus / Rod / Staff / Wand" ${state.itemCategoryFilter === "Arcane Focus / Rod / Staff / Wand" ? "selected" : ""}>Bastones / Varitas / Cetros</option>
                <option value="Tool" ${state.itemCategoryFilter === "Tool" ? "selected" : ""}>Herramientas</option>
                <option value="Gear" ${state.itemCategoryFilter === "Gear" ? "selected" : ""}>Equipo de Aventurero</option>
              </select>
              <select id="sel-item-rarity" class="input-select">
                <option value="ALL" ${state.itemRarityFilter === "ALL" ? "selected" : ""}>Mundanos + Mágicos</option>
                <option value="MUNDANE" ${state.itemRarityFilter === "MUNDANE" ? "selected" : ""}>Solo Mundanos (XPHB)</option>
                <option value="MAGIC" ${state.itemRarityFilter === "MAGIC" ? "selected" : ""}>Todos los Mágicos</option>
                <option value="common" ${state.itemRarityFilter === "common" ? "selected" : ""}>Común (Common)</option>
                <option value="uncommon" ${state.itemRarityFilter === "uncommon" ? "selected" : ""}>Poco Común (Uncommon)</option>
                <option value="rare" ${state.itemRarityFilter === "rare" ? "selected" : ""}>Raro (Rare)</option>
                <option value="very rare" ${state.itemRarityFilter === "very rare" ? "selected" : ""}>Muy Raro (Very Rare)</option>
                <option value="legendary" ${state.itemRarityFilter === "legendary" ? "selected" : ""}>Legendario (Legendary)</option>
              </select>
            </div>
          </div>
          <div class="browser-list">
            ${items
              .slice(0, 250)
              .map(
                (it) => `
              <button type="button" class="list-row ${previewIt?.id === it.id ? "selected" : ""}" data-preview-item="${escapeHtml(it.id)}">
                <div>
                  <div class="list-row-title">${escapeHtml(it.name)}</div>
                  <div class="list-row-sub">
                    ${escapeHtml(it.category)}
                    ${it.isWeapon ? ` · ${it.dmg1 || ""} ${it.dmgType || ""} ${it.mastery?.length ? `[${it.mastery[0]}]` : ""}` : ""}
                    ${it.isArmor ? ` · CA ${it.ac} (${it.armorType})` : ""}
                    ${it.isMagic ? ` · ${it.rarity}` : it.valueGp ? ` · ${it.valueGp} GP` : ""}
                  </div>
                </div>
                ${renderSourceBadge(it.source, it.division)}
              </button>`
              )
              .join("")}
          </div>
        </div>

        <div class="browser-detail-pane">
          ${
            previewIt
              ? `
            <div class="panel-header">
              <div>
                <h3 class="panel-title" style="font-size:19px;">${escapeHtml(previewIt.name)} ${renderSourceBadge(previewIt.source, previewIt.division)}</h3>
                <div style="font-size:12.5px;color:var(--text-muted);">
                  ${escapeHtml(previewIt.category)} · Rareza: <strong>${escapeHtml(previewIt.rarity)}</strong>
                  ${previewIt.weight ? ` · Peso: ${previewIt.weight} lb` : ""}
                  ${previewIt.valueGp ? ` · Valor: ${previewIt.valueGp} GP` : ""}
                  ${previewIt.reqAttune ? ` · <strong>Requiere Sintonización</strong>` : ""}
                </div>
              </div>
              <button type="button" class="btn btn-crimson" id="btn-add-item">+ Añadir al Inventario</button>
            </div>

            ${
              previewIt.isWeapon
                ? `<div class="panel-card" style="background:var(--bg-card);">
                    <strong>Daño:</strong> ${escapeHtml(previewIt.dmg1 || "—")} ${escapeHtml(previewIt.dmgType || "")}
                    ${previewIt.dmg2 ? ` (Versátil: ${escapeHtml(previewIt.dmg2)})` : ""} ·
                    <strong>Propiedades:</strong> ${escapeHtml((previewIt.properties || []).join(", ") || "Ninguna")}
                    ${previewIt.mastery?.length ? ` · <strong>Maestría:</strong> <span class="pill pill-crimson">${escapeHtml(previewIt.mastery.join(", "))}</span>` : ""}
                  </div>`
                : ""
            }
            ${
              previewIt.isArmor
                ? `<div class="panel-card" style="background:var(--bg-card);">
                    <strong>Clase de Armadura Base:</strong> ${previewIt.ac} (${escapeHtml(previewIt.armorType || "")})
                    ${previewIt.strengthReq ? ` · Req. FUE ${previewIt.strengthReq}` : ""}
                    ${previewIt.stealthDisadvantage ? ` · Desventaja en Sigilo` : ""}
                  </div>`
                : ""
            }

            ${masteryInfoHtml}
            <div class="entries-container">${renderEntries(previewIt.entries)}</div>`
              : ""
          }
        </div>
      </div>
    </div>
  `;

  vp.querySelectorAll("[data-apply-cls-pack]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const packKey = btn.dataset.applyClsPack;
      const entriesList = classPacks[packKey] || [];
      for (const entry of entriesList) {
        if (entry.value) {
          state.character.coins.gp = (state.character.coins.gp || 0) + Math.floor(entry.value / 100);
        } else if (entry.item) {
          let itemId = entry.item.toLowerCase();
          if (itemId === "druidic focus|xphb") itemId = "sprig of mistletoe|xphb";
          if (itemId === "holy symbol|xphb") itemId = "amulet|xphb";
          const exists = comp.items.find((i) => i.id === itemId);
          if (exists) {
            state.character.inventory.push({
              uid: "inv-" + Math.random().toString(36).slice(2, 9),
              itemId: exists.id,
              qty: entry.quantity || 1,
              equipped: exists.isWeapon || exists.isArmor || exists.isShield,
              attuned: false,
            });
          }
        }
      }
      showToast(`Equipo inicial Opción ${packKey} añadido al inventario`);
      renderAll();
    });
  });

  vp.querySelector("#btn-bg-50gp")?.addEventListener("click", () => {
    state.character.coins.gp = (state.character.coins.gp || 0) + 50;
    showToast("+50 GP añadidos al monedero");
    renderAll();
  });

  vp.querySelectorAll("[data-coin]").forEach((inp) => {
    inp.addEventListener("change", () => {
      state.character.coins[inp.dataset.coin] = Math.max(0, Number(inp.value || 0));
      persistDraft();
    });
  });

  vp.querySelectorAll("[data-inv-qty]").forEach((inp) => {
    inp.addEventListener("change", () => {
      const target = state.character.inventory.find((x) => x.uid === inp.dataset.invQty);
      if (target) target.qty = Math.max(1, Number(inp.value || 1));
      renderAll();
    });
  });

  vp.querySelectorAll("[data-inv-equip]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const target = state.character.inventory.find((x) => x.uid === cb.dataset.invEquip);
      if (target) target.equipped = cb.checked;
      renderAll();
    });
  });

  vp.querySelectorAll("[data-inv-attune]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const target = state.character.inventory.find((x) => x.uid === cb.dataset.invAttune);
      if (target) target.attuned = cb.checked;
      renderAll();
    });
  });

  vp.querySelectorAll("[data-inv-rm]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.character.inventory = state.character.inventory.filter((x) => x.uid !== btn.dataset.invRm);
      renderAll();
    });
  });

  vp.querySelector("#item-search-input")?.addEventListener("input", (e) => {
    state.itemSearch = e.target.value;
    const caret = e.target.selectionStart;
    renderMainViewport();
    const inp = document.getElementById("item-search-input");
    if (inp) {
      inp.focus();
      inp.setSelectionRange(caret, caret);
    }
  });
  vp.querySelector("#sel-item-cat")?.addEventListener("change", (e) => {
    state.itemCategoryFilter = e.target.value;
    renderMainViewport();
  });
  vp.querySelector("#sel-item-rarity")?.addEventListener("change", (e) => {
    state.itemRarityFilter = e.target.value;
    renderMainViewport();
  });
  vp.querySelectorAll("[data-preview-item]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.previewItemId = btn.dataset.previewItem;
      renderMainViewport();
    });
  });
  vp.querySelector("#btn-add-item")?.addEventListener("click", () => {
    if (!previewIt) return;
    state.character.inventory.push({
      uid: "inv-" + Math.random().toString(36).slice(2, 9),
      itemId: previewIt.id,
      qty: 1,
      equipped: false,
      attuned: false,
    });
    showToast(`${previewIt.name} añadido al inventario`);
    renderAll();
  });
}

// ============================================================================
// STEP 6: PORTRAIT & BIOGRAPHICAL DETAILS
// ============================================================================
function renderDetailsStep(vp) {
  const c = state.character;
  const d = c.details || {};
  const alignments = [
    "Lawful Good", "Neutral Good", "Chaotic Good",
    "Lawful Neutral", "Neutral", "Chaotic Neutral",
    "Lawful Evil", "Neutral Evil", "Chaotic Evil", "Unaligned",
  ];

  vp.innerHTML = `
    <div class="grid-2">
      <div class="panel-card">
        <div class="panel-header">
          <h2 class="panel-title">Identidad y Retrato</h2>
          <button type="button" class="btn btn-gold btn-sm" id="btn-details-portrait">Abrir Galería de Aurora (${state.portraits.length})</button>
        </div>

        <div class="identity-hero">
          <img src="${escapeHtml(c.portraitUrl)}" alt="Retrato" style="width:125px;height:125px;object-fit:cover;border-radius:10px;border:2px solid var(--accent-gold);flex-shrink:0;" />
          <div class="identity-fields">
            <div>
              <label style="font-size:12px;color:var(--text-muted);">Nombre del Personaje</label>
              <input type="text" class="input-text" data-char-field="name" value="${escapeHtml(c.name)}" />
            </div>
            <div class="grid-2">
              <div>
                <label style="font-size:12px;color:var(--text-muted);">Jugador</label>
                <input type="text" class="input-text" data-char-field="playerName" value="${escapeHtml(c.playerName || "")}" />
              </div>
              <div>
                <label style="font-size:12px;color:var(--text-muted);">Alineamiento</label>
                <select class="input-select" data-char-field="alignment">
                  ${alignments.map((al) => `<option value="${al}" ${c.alignment === al ? "selected" : ""}>${al}</option>`).join("")}
                </select>
              </div>
            </div>
          </div>
        </div>

        <div class="grid-3" style="margin-bottom:10px;">
          <div><label style="font-size:12px;color:var(--text-muted);">Fe / Deidad</label><input type="text" class="input-text" data-char-field="deity" value="${escapeHtml(c.deity || "")}" /></div>
          <div><label style="font-size:12px;color:var(--text-muted);">Edad</label><input type="text" class="input-text" data-det-field="age" value="${escapeHtml(d.age || "")}" /></div>
          <div><label style="font-size:12px;color:var(--text-muted);">Altura</label><input type="text" class="input-text" data-det-field="height" value="${escapeHtml(d.height || "")}" /></div>
          <div><label style="font-size:12px;color:var(--text-muted);">Peso</label><input type="text" class="input-text" data-det-field="weight" value="${escapeHtml(d.weight || "")}" /></div>
          <div><label style="font-size:12px;color:var(--text-muted);">Ojos</label><input type="text" class="input-text" data-det-field="eyes" value="${escapeHtml(d.eyes || "")}" /></div>
          <div><label style="font-size:12px;color:var(--text-muted);">Cabello / Piel</label><input type="text" class="input-text" data-det-field="hair" value="${escapeHtml(d.hair || "")}" /></div>
        </div>
      </div>

      <div class="panel-card">
        <div class="panel-header">
          <h2 class="panel-title">Personalidad e Historia</h2>
        </div>
        <div style="display:grid;gap:10px;">
          <div>
            <label style="font-size:12px;color:var(--text-muted);">Rasgos de Personalidad</label>
            <textarea class="input-textarea" style="min-height:58px;" data-det-field="personality">${escapeHtml(d.personality || "")}</textarea>
          </div>
          <div class="grid-2">
            <div>
              <label style="font-size:12px;color:var(--text-muted);">Ideales</label>
              <textarea class="input-textarea" style="min-height:58px;" data-det-field="ideals">${escapeHtml(d.ideals || "")}</textarea>
            </div>
            <div>
              <label style="font-size:12px;color:var(--text-muted);">Vínculos y Defectos</label>
              <textarea class="input-textarea" style="min-height:58px;" data-det-field="bonds">${escapeHtml(d.bonds || "")}</textarea>
            </div>
          </div>
          <div>
            <label style="font-size:12px;color:var(--text-muted);">Historia del Personaje (Backstory)</label>
            <textarea class="input-textarea" style="min-height:110px;" data-det-field="backstory">${escapeHtml(d.backstory || "")}</textarea>
          </div>
        </div>
      </div>
    </div>
  `;

  vp.querySelector("#btn-details-portrait")?.addEventListener("click", openPortraitDialog);
  vp.querySelectorAll("[data-char-field]").forEach((inp) => {
    inp.addEventListener("input", () => {
      state.character[inp.dataset.charField] = inp.value;
      renderSidebar();
      persistDraft();
    });
  });
  vp.querySelectorAll("[data-det-field]").forEach((inp) => {
    inp.addEventListener("input", () => {
      state.character.details[inp.dataset.detField] = inp.value;
      persistDraft();
    });
  });
}

// ============================================================================
// INTERACTIVE CHARACTER SHEET VIEW
// ============================================================================
function renderCharacterSheetView(vp) {
  const comp = filteredCompendium();
  const sh = state.sheet;
  const c = state.character;

  const grantedIdsSet = new Set((sh.grantedSpells || []).map((gs) => gs.spell?.id).filter(Boolean));
  const seenChosenIds = new Set();
  const chosenSpells = [
    ...(c.selectedCantripIds || []),
    ...(c.preparedSpellIds || []),
  ]
    .filter((id) => {
      if (!id || grantedIdsSet.has(id) || seenChosenIds.has(id)) return false;
      seenChosenIds.add(id);
      return true;
    })
    .map((id) => comp.spells.find((s) => s.id === id))
    .filter(Boolean);

  vp.innerHTML = `
    <div class="sheet-container">
      <div class="sheet-banner">
        <div class="sheet-banner-hero">
          <img class="sheet-portrait" src="${escapeHtml(c.portraitUrl)}" alt="" />
          <div class="sheet-banner-info">
            <h1 style="margin:0;font-size:clamp(19px, 2.2vw, 24px);color:var(--accent-gold);overflow-wrap:anywhere;">${escapeHtml(c.name)}</h1>
            <div style="font-size:14px;color:var(--text-main);margin-top:3px;">
              Nivel ${sh.level} · ${escapeHtml(sh.species?.name || "")} ${c.speciesLineage ? `(${escapeHtml(c.speciesLineage)})` : ""} ·
              ${escapeHtml(sh.cls?.name || "")} ${sh.subclass ? `— ${escapeHtml(sh.subclass.name)}` : ""}
            </div>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:2px;">
              Trasfondo: ${escapeHtml(sh.background?.name || "—")} · Alineamiento: ${escapeHtml(c.alignment || "—")} · Idiomas: ${escapeHtml((c.languages || []).join(", "))}
            </div>
          </div>
        </div>
        <div class="no-print" style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn btn-ghost" onclick="window.print()">Imprimir Vista</button>
          <button type="button" class="btn btn-ghost" style="border-color:var(--accent-gold);color:var(--accent-gold);" id="btn-sheet-roll20">Exportar Roll20 JSON</button>
          <button type="button" class="btn btn-crimson" id="btn-sheet-pdf">Exportar Hoja PDF (Aurora 2024)</button>
        </div>
      </div>

      <div class="abilities-row" style="margin-bottom:16px;">
        ${ABILITIES.map((ab) => {
          const b = sh.breakdown[ab.key];
          const sv = sh.savingThrows[ab.key];
          return `
            <div class="ability-card">
              <div style="font-size:11.5px;font-weight:700;color:var(--text-muted);">${ab.name.toUpperCase()}</div>
              <div class="ability-card-total">${b.total}</div>
              <div class="ability-card-mod">${formatMod(b.mod)}</div>
              <div style="font-size:12px;color:${sv.proficient ? "var(--accent-gold)" : "var(--text-muted)"};">
                ${sv.proficient ? "●" : "○"} Salvación: <strong>${formatMod(sv.total)}</strong>
              </div>
            </div>`;
        }).join("")}
      </div>

      <div class="sheet-3col">
        <!-- Left Col: Skills -->
        <div class="panel-card">
          <h3 class="panel-title" style="margin-bottom:10px;">Habilidades (Skills)</h3>
          ${SKILLS.map((sk) => {
            const s = sh.skills[sk.key];
            return `
              <div class="skill-row">
                <div>
                  <span class="prof-dot ${s.expertise ? "exp" : s.proficient ? "prof" : ""}"></span>
                  ${escapeHtml(sk.name)} <span style="color:var(--text-dim);font-size:11px;">(${sk.ability.toUpperCase()})</span>
                </div>
                <strong style="color:${s.proficient ? "var(--accent-gold)" : "var(--text-main)"};">${formatMod(s.total)}</strong>
              </div>`;
          }).join("")}
        </div>

        <!-- Center Col: Combat, Attacks, Feats, Features -->
        <div>
          <div class="panel-card">
            <h3 class="panel-title" style="margin-bottom:10px;">Ataques y Maestrías de Armas</h3>
            ${
              sh.attacks.length
                ? `
              <div class="entry-table-wrap">
              <table class="entry-table">
                <thead><tr><th>Arma</th><th>Ataque</th><th>Daño</th><th>Maestría 2024</th></tr></thead>
                <tbody>
                  ${sh.attacks
                    .map(
                      (a) => `
                    <tr>
                      <td><strong>${escapeHtml(a.name)}</strong><div style="font-size:11px;color:var(--text-muted);">${escapeHtml(a.properties)}</div></td>
                      <td><strong>${escapeHtml(a.toHit)}</strong></td>
                      <td>${escapeHtml(a.damage)}</td>
                      <td>${a.mastery ? `<span class="pill ${a.masteryUnlocked ? "pill-crimson" : ""}">${escapeHtml(a.mastery)}${a.masteryUnlocked ? " ✓" : ""}</span>` : "—"}</td>
                    </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
              </div>`
                : `<div style="color:var(--text-muted);font-size:13px;">Equipa armas en la pestaña Objetos y Equipo para calcular tus ataques automáticamente.</div>`
            }
          </div>

          <div class="panel-card">
            <h3 class="panel-title" style="margin-bottom:10px;">Dotes y Estilos de Pelea</h3>
            ${sh.activeFeats
              .map(
                (af) => `
              <div style="margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid var(--border-subtle);">
                <div style="font-weight:700;color:var(--accent-gold);">${escapeHtml(af.feat.name)} <span style="font-weight:400;font-size:12px;color:var(--text-muted);">(${escapeHtml(af.sourceLabel)})</span></div>
                ${renderEntries(af.feat.entries)}
              </div>`
              )
              .join("")}
          </div>

          ${
            sh.activeOptionalFeatures?.length > 0 || (sh.specialMeta?.orders || []).some((o) => c.classSpecialChoices?.[o.key])
              ? `
            <div class="panel-card">
              <h3 class="panel-title" style="margin-bottom:10px;">Opciones Especiales de Clase (Invocaciones / Metamagia / Maniobras / Órdenes)</h3>
              ${(sh.specialMeta?.orders || [])
                .map((ord) => {
                  const chosenVal = c.classSpecialChoices?.[ord.key];
                  const optObj = ord.options.find((x) => x.id === chosenVal);
                  return optObj
                    ? `<div style="margin-bottom:10px;padding-bottom:8px;border-bottom:1px solid var(--border-subtle);">
                        <div style="font-weight:700;color:var(--accent-gold);">${escapeHtml(optObj.name)} <span style="font-weight:400;font-size:12px;color:var(--text-muted);">(${escapeHtml(ord.title)})</span></div>
                        <div style="font-size:12.5px;color:#d6dceb;">${escapeHtml(optObj.desc)}</div>
                      </div>`
                    : "";
                })
                .join("")}
              ${(sh.activeOptionalFeatures || [])
                .map(
                  (ao) => `
                <details style="margin-bottom:8px;background:var(--bg-card);padding:8px 12px;border-radius:6px;" open>
                  <summary style="cursor:pointer;font-weight:700;color:#ff9aa2;">${escapeHtml(ao.opt.name)} <span style="color:var(--text-muted);font-weight:400;font-size:12px;">(${escapeHtml(ao.groupTitle)})</span></summary>
                  <div style="margin-top:8px;">${renderEntries(ao.opt.entries)}</div>
                </details>`
                )
                .join("")}
            </div>`
              : ""
          }

          <div class="panel-card">
            <h3 class="panel-title" style="margin-bottom:10px;">Rasgos de Clase y Subclase (Nv. 1–${sh.level})</h3>
            ${sh.unlockedFeatures
              .map(
                (f) => `
              <details style="margin-bottom:8px;background:var(--bg-card);padding:8px 12px;border-radius:6px;">
                <summary style="cursor:pointer;font-weight:700;color:var(--accent-gold);">Nv. ${f.level} · ${escapeHtml(f.name)} <span style="color:var(--text-muted);font-weight:400;font-size:12px;">(${escapeHtml(f.origin)})</span></summary>
                <div style="margin-top:8px;">${renderEntries(f.entries)}</div>
              </details>`
              )
              .join("")}
          </div>
        </div>

        <!-- Right Col: Spells & Equipment -->
        <div>
          <div class="panel-card">
            <h3 class="panel-title" style="margin-bottom:10px;">Conjuros (${chosenSpells.length + (sh.grantedSpells?.length || 0)})</h3>
            ${
              scOrSpellsHtml(sh.spellcasting, chosenSpells, sh.grantedSpells || [])
            }
          </div>

          <div class="panel-card">
            <h3 class="panel-title" style="margin-bottom:10px;">Equipo, Herramientas y Riqueza</h3>
            ${
              sh.grantedTools?.length
                ? `<div style="font-size:12px;color:var(--text-muted);margin-bottom:8px;"><strong>Herramientas:</strong> ${escapeHtml(sh.grantedTools.join(", "))}</div>`
                : ""
            }
            <div class="filter-bar" style="margin-bottom:10px;">
              ${["pp", "gp", "ep", "sp", "cp"]
                .map((k) => `<span class="pill pill-gold">${c.coins?.[k] || 0} ${k.toUpperCase()}</span>`)
                .join("")}
            </div>
            <ul class="entry-list">
              ${sh.inventory
                .map(
                  (i) =>
                    `<li class="entry-li">${i.qty}x <strong>${escapeHtml(i.item.name)}</strong> ${i.equipped ? '<span class="pill-src">Equipado</span>' : ""} ${i.attuned ? '<span class="pill pill-crimson">Sintonizado</span>' : ""}</li>`
                )
                .join("")}
            </ul>
          </div>
        </div>
      </div>
    </div>
  `;

  vp.querySelector("#btn-sheet-pdf")?.addEventListener("click", exportPdfCharacterSheet);
  vp.querySelector("#btn-sheet-roll20")?.addEventListener("click", exportRoll20CharacterJson);
}

function scOrSpellsHtml(sc, spells, grantedSpells = []) {
  if (!sc && spells.length === 0 && grantedSpells.length === 0) {
    return `<div style="color:var(--text-muted);font-size:12.5px;">Sin conjuros seleccionados.</div>`;
  }
  const header = sc
    ? `<div style="margin-bottom:8px;font-size:12.5px;">CD <strong>${sc.saveDc}</strong> · Ataque <strong>${sc.attackBonus}</strong> (${sc.abilityShort})</div>`
    : "";
  const grantedHtml = grantedSpells
    .map(
      (gs) =>
        `<div style="padding:4px 0;border-bottom:1px solid rgba(255,255,255,0.05);font-size:12.5px;">
          <button type="button" class="ref-link" data-ref-type="spell" data-ref-name="${escapeHtml(gs.spell.name)}" data-ref-src="${escapeHtml(gs.spell.source)}">${escapeHtml(gs.spell.name)}</button>
          <span style="color:var(--accent-gold);font-size:11px;"> [${escapeHtml(gs.sourceLabel)}]</span>
        </div>`
    )
    .join("");
  const list = spells
    .map(
      (s) =>
        `<div style="padding:4px 0;border-bottom:1px solid rgba(255,255,255,0.05);font-size:12.5px;">
          <button type="button" class="ref-link" data-ref-type="spell" data-ref-name="${escapeHtml(s.name)}" data-ref-src="${escapeHtml(s.source)}">${escapeHtml(s.name)}</button>
          <span style="color:var(--text-muted);font-size:11.5px;"> (${s.level === 0 ? "Truco" : `Nv.${s.level}`})</span>
        </div>`
    )
    .join("");
  return header + grantedHtml + list;
}

// ============================================================================
// CHARACTER PERSISTENCE, PORTRAIT DIALOG, REF POPUPS & PDF EXPORT
// ============================================================================
async function saveCurrentCharacter() {
  recompute();
  const sh = state.sheet;
  const payload = {
    ...state.character,
    summary: {
      speciesName: sh.species?.name || "",
      className: sh.cls?.name || "",
      subclassName: sh.subclass?.name || "",
      backgroundName: sh.background?.name || "",
    },
  };
  const res = await fetch("/api/characters", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  state.character.id = data.id;
  persistDraft();

  const listRes = await fetch("/api/characters");
  state.savedCharacters = (await listRes.json()).characters || [];
  showToast(`Personaje "${state.character.name}" guardado en Aurora2024`);
}

async function loadCharacterById(id) {
  const res = await fetch(`/api/characters/${encodeURIComponent(id)}`);
  if (!res.ok) return;
  const data = await res.json();
  state.character = { ...createBlankCharacter(), ...data };
  state.previewSpeciesId = state.character.speciesId;
  state.previewBgId = state.character.backgroundId;
  state.previewClassId = state.character.classId;
  state.mainTab = "build";
  showToast(`Cargado: ${state.character.name}`);
  renderAll();
}

async function deleteCharacterById(id) {
  await fetch(`/api/characters/${encodeURIComponent(id)}`, { method: "DELETE" });
  const listRes = await fetch("/api/characters");
  state.savedCharacters = (await listRes.json()).characters || [];
  showToast("Personaje eliminado");
  renderAll();
}

function createNewCharacterFlow() {
  state.character = createBlankCharacter();
  if (state.portraits.length > 0) {
    state.character.portraitUrl = state.portraits[0].url;
  }
  state.mainTab = "build";
  state.buildStep = "origins";
  showToast("Nuevo personaje iniciado");
  renderAll();
}

async function exportPdfCharacterSheet() {
  recompute();
  showToast("Generando hoja de personaje PDF estilo Aurora...");
  try {
    const res = await fetch("/api/export/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        character: state.character,
        computed: state.sheet,
        enabledSources: [...state.enabledSources],
      }),
    });
    if (!res.ok) throw new Error(await res.text());
    const savedPath = res.headers.get("X-Saved-Path") || "";
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(state.character.name || "Personaje").replace(/\s+/g, "_")}_2024.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    showToast(savedPath ? `PDF exportado y guardado en characters/pdfs` : "PDF exportado correctamente");
  } catch (err) {
    showToast("Error al generar PDF: " + err.message);
  }
}

async function exportRoll20CharacterJson() {
  recompute();
  showToast("Generando JSON compatible con Roll20...");
  try {
    const res = await fetch("/api/export/roll20", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        character: state.character,
        computed: state.sheet,
        enabledSources: [...state.enabledSources],
      }),
    });
    if (!res.ok) throw new Error(await res.text());
    const savedPath = res.headers.get("X-Saved-Path") || "";
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(state.character.name || "Personaje").replace(/\s+/g, "_")}_Roll20.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    showToast(
      savedPath
        ? "JSON Roll20 exportado y guardado en characters/roll20"
        : "JSON Roll20 exportado correctamente"
    );
  } catch (err) {
    showToast("Error al exportar JSON Roll20: " + err.message);
  }
}

// --- Portrait Dialog ---
function openPortraitDialog() {
  const dlg = document.getElementById("portrait-dialog");
  if (!dlg) return;
  const searchInp = document.getElementById("portrait-search");
  if (searchInp) searchInp.value = "";
  renderPortraitGrid("");
  dlg.showModal();
}

function renderPortraitGrid(filterText) {
  const grid = document.getElementById("portrait-dialog-grid");
  if (!grid) return;
  const cat = state.portraitCategoryFilter || "ALL";
  document.querySelectorAll("[data-img-cat]").forEach((btn) => {
    const active = btn.dataset.imgCat === cat;
    btn.classList.toggle("btn-gold", active);
    btn.classList.toggle("btn-ghost", !active);
  });
  const q = (filterText || "").trim().toLowerCase();
  const list = state.portraits.filter((p) => {
    if (cat !== "ALL" && p.source !== cat) return false;
    if (q && !p.name.toLowerCase().includes(q) && !p.filename.toLowerCase().includes(q)) return false;
    return true;
  });
  grid.innerHTML = list.length
    ? list
        .slice(0, 400)
        .map(
          (p) => `
          <button type="button" class="portrait-tile" data-pick-portrait="${escapeHtml(p.url)}">
            <img src="${escapeHtml(p.url)}" loading="lazy" alt="${escapeHtml(p.name)}" />
            <div class="portrait-tile-name">${escapeHtml(p.name)}</div>
          </button>`
        )
        .join("")
    : `<div style="grid-column:1/-1;color:var(--text-muted);padding:16px;">No hay imágenes en esta categoría aún.</div>`;

  grid.querySelectorAll("[data-pick-portrait]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.character.portraitUrl = btn.dataset.pickPortrait;
      document.getElementById("portrait-dialog")?.close();
      renderAll();
    });
  });
}

// --- 5e.tools Cross-Reference Dialog ---
function openRefDialog(type, name, src) {
  const dlg = document.getElementById("ref-dialog");
  const titleEl = document.getElementById("ref-dialog-title");
  const bodyEl = document.getElementById("ref-dialog-body");
  if (!dlg || !state.compendium) return;

  const targetName = (name || "").toLowerCase();
  let found = null;
  if (type === "spell") {
    found = state.compendium.spells.find((s) => s.name.toLowerCase() === targetName);
  } else if (type === "item") {
    found = state.compendium.items.find((i) => i.name.toLowerCase() === targetName);
  } else if (type === "feat") {
    found = state.compendium.feats.find((f) => f.name.toLowerCase() === targetName);
  }

  titleEl.textContent = found ? `${found.name} (${found.source})` : `${name} (${src})`;
  if (!found) {
    bodyEl.innerHTML = `<p style="color:var(--text-muted);">Entrada referenciada en ${escapeHtml(src)}.</p>`;
  } else if (type === "spell") {
    bodyEl.innerHTML = `
      <div style="font-size:12.5px;color:var(--text-muted);margin-bottom:10px;">
        ${found.level === 0 ? "Truco" : `Nivel ${found.level}`} · ${escapeHtml(found.school)} · ${escapeHtml(found.time)} · ${escapeHtml(found.range)} · ${escapeHtml(found.duration)}
      </div>
      ${renderEntries(found.entries)}
      ${found.entriesHigherLevel ? renderEntries(found.entriesHigherLevel) : ""}
    `;
  } else {
    bodyEl.innerHTML = renderEntries(found.entries);
  }

  dlg.showModal();
}

// --- Global Event Listeners ---
function bindGlobalEvents() {
  document.querySelectorAll(".main-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.mainTab = btn.dataset.mainTab;
      renderAll();
    });
  });

  document.querySelectorAll(".sub-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.mainTab = "build";
      state.buildStep = btn.dataset.buildStep;
      renderAll();
    });
  });

  document.getElementById("btn-new-char")?.addEventListener("click", createNewCharacterFlow);
  document.getElementById("btn-save-char")?.addEventListener("click", saveCurrentCharacter);
  document.getElementById("btn-export-roll20")?.addEventListener("click", exportRoll20CharacterJson);
  document.getElementById("btn-export-pdf")?.addEventListener("click", exportPdfCharacterSheet);

  document.getElementById("btn-toggle-sidebar")?.addEventListener("click", () => toggleSidebarDrawer());
  document.getElementById("sidebar-backdrop")?.addEventListener("click", () => toggleSidebarDrawer(false));
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") toggleSidebarDrawer(false);
  });
  window.addEventListener("resize", () => {
    if (window.innerWidth > 960) toggleSidebarDrawer(false);
  });

  // Delegated click handler for 5e.tools inline {@spell}/{@item}/{@feat} links, dialog closes, division filters & nested sub-choices
  document.addEventListener("click", (e) => {
    const divChip = e.target.closest("[data-div-scope]");
    if (divChip) {
      const scope = divChip.dataset.divScope;
      const val = divChip.dataset.divVal || "ALL";
      if (scope && state.divisionFilters) {
        state.divisionFilters[scope] = val;
        renderMainViewport();
      }
      return;
    }

    const refBtn = e.target.closest(".ref-link, [data-ref-type]");
    if (refBtn && refBtn.dataset.refType) {
      openRefDialog(refBtn.dataset.refType, refBtn.dataset.refName, refBtn.dataset.refSrc);
      return;
    }
    const closeBtn = e.target.closest("[data-close-dialog]");
    if (closeBtn) {
      document.getElementById(closeBtn.dataset.closeDialog)?.close();
      return;
    }

    const skBtn = e.target.closest("[data-sub-skill]");
    if (skBtn) {
      const scObj = getSubChoiceObj(skBtn.dataset.subSkill);
      const pKey = skBtn.dataset.skKey;
      const val = skBtn.dataset.skVal;
      const max = Number(skBtn.dataset.skMax || 1);
      if (!scObj.skills) scObj.skills = {};
      const cur = [...(scObj.skills[pKey] || [])];
      const idx = cur.indexOf(val);
      if (idx >= 0) cur.splice(idx, 1);
      else if (cur.length < max) cur.push(val);
      else {
        cur.shift();
        cur.push(val);
      }
      scObj.skills[pKey] = cur;
      renderAll();
      return;
    }

    const expBtn = e.target.closest("[data-sub-exp]");
    if (expBtn) {
      const scObj = getSubChoiceObj(expBtn.dataset.subExp);
      const val = expBtn.dataset.expVal;
      const max = Number(expBtn.dataset.expMax || 1);
      const cur = [...(scObj.expertise || [])];
      const idx = cur.indexOf(val);
      if (idx >= 0) cur.splice(idx, 1);
      else if (cur.length < max) cur.push(val);
      else {
        cur.shift();
        cur.push(val);
      }
      scObj.expertise = cur;
      renderAll();
      return;
    }

    const toolBtn = e.target.closest("[data-sub-tool]");
    if (toolBtn) {
      const scObj = getSubChoiceObj(toolBtn.dataset.subTool);
      const val = toolBtn.dataset.toolVal;
      const max = Number(toolBtn.dataset.toolMax || 1);
      const cur = [...(scObj.tools || [])];
      const idx = cur.indexOf(val);
      if (idx >= 0) cur.splice(idx, 1);
      else if (cur.length < max) cur.push(val);
      else {
        cur.shift();
        cur.push(val);
      }
      scObj.tools = cur;
      renderAll();
    }
  });

  // Delegated change handler for nested sub-choice dropdowns (Spells, Variant, Ability, Bound Cantrip)
  document.addEventListener("change", (e) => {
    const varSel = e.target.closest("[data-sub-variant]");
    if (varSel) {
      const scObj = getSubChoiceObj(varSel.dataset.subVariant);
      scObj.variant = varSel.value;
      scObj.spells = {}; // reset spell picks when changing spell list variant
      renderAll();
      return;
    }

    const abSel = e.target.closest("[data-sub-ability]");
    if (abSel) {
      const scObj = getSubChoiceObj(abSel.dataset.subAbility);
      scObj.ability = abSel.value;
      renderAll();
      return;
    }

    const spSel = e.target.closest("[data-sub-spell]");
    if (spSel) {
      const scObj = getSubChoiceObj(spSel.dataset.subSpell);
      const pKey = spSel.dataset.pickerKey;
      const pIdx = Number(spSel.dataset.pickerIdx || 0);
      if (!scObj.spells) scObj.spells = {};
      const arr = [...(scObj.spells[pKey] || [])];
      arr[pIdx] = spSel.value;
      scObj.spells[pKey] = arr;
      renderAll();
      return;
    }

    const cbSel = e.target.closest("[data-sub-cantrip]");
    if (cbSel) {
      const scObj = getSubChoiceObj(cbSel.dataset.subCantrip);
      scObj.boundCantrip = cbSel.value;
      renderAll();
    }
  });

  // Light dismiss on backdrop click for <dialog>
  document.querySelectorAll("dialog.aurora-dialog").forEach((dlg) => {
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
  });

  document.querySelectorAll("[data-img-cat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.portraitCategoryFilter = btn.dataset.imgCat;
      const searchVal = document.getElementById("portrait-search")?.value || "";
      renderPortraitGrid(searchVal);
    });
  });

  document.getElementById("portrait-search")?.addEventListener("input", (e) => {
    renderPortraitGrid(e.target.value);
  });

  document.getElementById("portrait-upload-input")?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch("/api/portraits/upload", { method: "POST", body: fd });
    if (res.ok) {
      const uploaded = await res.json();
      state.portraits.unshift(uploaded);
      state.character.portraitUrl = uploaded.url;
      document.getElementById("portrait-dialog")?.close();
      showToast("Retrato personalizado subido");
      renderAll();
    }
  });
}

init();
