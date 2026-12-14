/**
 * D&D 5.5e / 2024 Character Rules & Calculation Engine for Aurora 2024.
 */

export const ABILITIES = [
  { key: "str", name: "Fuerza", short: "FUE", en: "Strength" },
  { key: "dex", name: "Destreza", short: "DES", en: "Dexterity" },
  { key: "con", name: "Constitución", short: "CON", en: "Constitution" },
  { key: "int", name: "Inteligencia", short: "INT", en: "Intelligence" },
  { key: "wis", name: "Sabiduría", short: "SAB", en: "Wisdom" },
  { key: "cha", name: "Carisma", short: "CAR", en: "Charisma" },
];

export const SKILLS = [
  { key: "acrobatics", name: "Acrobacias", en: "Acrobatics", ability: "dex" },
  { key: "animal handling", name: "Trato con Animales", en: "Animal Handling", ability: "wis" },
  { key: "arcana", name: "Conocimiento Arcano", en: "Arcana", ability: "int" },
  { key: "athletics", name: "Atletismo", en: "Athletics", ability: "str" },
  { key: "deception", name: "Engaño", en: "Deception", ability: "cha" },
  { key: "history", name: "Historia", en: "History", ability: "int" },
  { key: "insight", name: "Perspicacia", en: "Insight", ability: "wis" },
  { key: "intimidation", name: "Intimidación", en: "Intimidation", ability: "cha" },
  { key: "investigation", name: "Investigación", en: "Investigation", ability: "int" },
  { key: "medicine", name: "Medicina", en: "Medicine", ability: "wis" },
  { key: "nature", name: "Naturaleza", en: "Nature", ability: "int" },
  { key: "perception", name: "Percepción", en: "Perception", ability: "wis" },
  { key: "performance", name: "Interpretación", en: "Performance", ability: "cha" },
  { key: "persuasion", name: "Persuasión", en: "Persuasion", ability: "cha" },
  { key: "religion", name: "Religión", en: "Religion", ability: "int" },
  { key: "sleight of hand", name: "Juego de Manos", en: "Sleight of Hand", ability: "dex" },
  { key: "stealth", name: "Sigilo", en: "Stealth", ability: "dex" },
  { key: "survival", name: "Supervivencia", en: "Survival", ability: "wis" },
];

export const STANDARD_ARRAY = [15, 14, 13, 12, 10, 8];

export const POINT_BUY_COSTS = {
  8: 0,
  9: 1,
  10: 2,
  11: 3,
  12: 4,
  13: 5,
  14: 7,
  15: 9,
};

export const COMMON_LANGUAGES_2024 = [
  "Common",
  "Common Sign Language",
  "Draconic",
  "Dwarvish",
  "Elvish",
  "Giant",
  "Gnomish",
  "Goblin",
  "Halfling",
  "Orc",
  "Abyssal",
  "Celestial",
  "Deep Speech",
  "Infernal",
  "Primordial",
  "Sylvan",
  "Undercommon",
];

export const ARTISAN_TOOLS_2024 = [
  "Alchemist's Supplies",
  "Brewer's Supplies",
  "Calligrapher's Supplies",
  "Carpenter's Tools",
  "Cartographer's Tools",
  "Cobbler's Tools",
  "Cook's Utensils",
  "Glassblower's Tools",
  "Jeweler's Tools",
  "Leatherworker's Tools",
  "Mason's Tools",
  "Painter's Supplies",
  "Potter's Tools",
  "Smith's Tools",
  "Tinker's Tools",
  "Weaver's Tools",
  "Woodcarver's Tools",
];

export const MUSICAL_INSTRUMENTS_2024 = [
  "Bagpipes",
  "Drum",
  "Dulcimer",
  "Flute",
  "Horn",
  "Lute",
  "Lyre",
  "Pan Flute",
  "Shawm",
  "Viol",
];

const SCHOOL_CODE_TO_NAME = {
  a: "Abjuration",
  c: "Conjuration",
  d: "Divination",
  e: "Enchantment",
  v: "Evocation",
  i: "Illusion",
  n: "Necromancy",
  t: "Transmutation",
};

export function filterSpellsBy5eExpr(spells, expr) {
  if (!expr) return [];
  const clauses = String(expr)
    .split("|")
    .map((s) => s.trim())
    .filter(Boolean);

  let reqLevels = null;
  let reqClasses = null;
  let reqSchools = null;
  let reqRitual = false;

  for (const cl of clauses) {
    const [rawK, rawV] = cl.split("=").map((x) => (x || "").trim());
    const k = rawK.toLowerCase();
    const vals = (rawV || "")
      .split(";")
      .map((x) => x.trim().toLowerCase())
      .filter(Boolean);

    if (k === "level") {
      reqLevels = vals.map((v) => Number(v)).filter((n) => !Number.isNaN(n));
    } else if (k === "class") {
      reqClasses = vals;
    } else if (k === "school") {
      reqSchools = vals.map((code) => (SCHOOL_CODE_TO_NAME[code] || code).toLowerCase());
    } else if (k.includes("miscellaneous") && vals.includes("ritual")) {
      reqRitual = true;
    }
  }

  return (spells || []).filter((sp) => {
    if (reqLevels && !reqLevels.includes(Number(sp.level))) return false;
    if (reqClasses && !(sp.classes || []).some((c) => reqClasses.includes(c.toLowerCase()))) return false;
    if (reqSchools && !reqSchools.includes((sp.school || "").toLowerCase())) return false;
    if (reqRitual && !sp.ritual) return false;
    return true;
  });
}

export function describeSpellExpr(expr, count = 1) {
  const clauses = String(expr || "")
    .split("|")
    .map((s) => s.trim())
    .filter(Boolean);
  let lvlTxt = "Conjuro";
  let clsTxt = "";
  let schTxt = "";
  let ritTxt = "";

  for (const cl of clauses) {
    const [rawK, rawV] = cl.split("=").map((x) => (x || "").trim());
    const k = rawK.toLowerCase();
    const vals = (rawV || "").split(";").map((x) => x.trim()).filter(Boolean);
    if (k === "level") {
      if (vals.length === 1 && vals[0] === "0") {
        lvlTxt = count > 1 ? "Trucos" : "Truco";
      } else if (vals.length === 1) {
        lvlTxt = count > 1 ? `Conjuros de Nivel ${vals[0]}` : `Conjuro de Nivel ${vals[0]}`;
      } else {
        lvlTxt = `${count > 1 ? "Conjuros" : "Conjuro"} Nv. ${vals[0]}–${vals[vals.length - 1]}`;
      }
    } else if (k === "class") {
      clsTxt = ` de ${vals.map((v) => v[0].toUpperCase() + v.slice(1)).join("/")}`;
    } else if (k === "school") {
      schTxt = ` (${vals.map((c) => SCHOOL_CODE_TO_NAME[c.toLowerCase()] || c).join(" / ")})`;
    } else if (k.includes("miscellaneous") && vals.map((v) => v.toLowerCase()).includes("ritual")) {
      ritTxt = " [Ritual]";
    }
  }
  if (!clsTxt && lvlTxt.startsWith("Truco")) {
    clsTxt = " (cualquier clase)";
  }
  return `${count} ${lvlTxt}${ritTxt}${clsTxt}${schTxt}`;
}

export function extractSpellGrantsAndPickers(additionalSpells, characterLevel, maxSpellSlotLevel, savedSubChoice, lockedVariant = "") {
  if (!Array.isArray(additionalSpells) || additionalSpells.length === 0) {
    return { variantOptions: [], lockedVariant: "", activeVariant: "", abilityOptions: [], fixedSpellIds: [], spellPickers: [] };
  }

  // Exclusive named blocks if >1 block and all have .name (except Light Bringer which grants both blocks)
  const allNamed =
    additionalSpells.length > 1 &&
    additionalSpells.every((b) => Boolean(b.name)) &&
    !(additionalSpells.length === 2 && additionalSpells[0].name === "Light");

  let activeBlocks = additionalSpells;
  let variantOptions = [];
  let activeVariant = "";

  if (allNamed) {
    variantOptions = additionalSpells.map((b) => b.name);
    activeVariant =
      lockedVariant && variantOptions.includes(lockedVariant)
        ? lockedVariant
        : variantOptions.includes(savedSubChoice?.variant)
        ? savedSubChoice.variant
        : variantOptions[0];
    activeBlocks = additionalSpells.filter((b) => b.name === activeVariant);
  }

  const abilitySet = new Set();
  const fixedSpellIds = [];
  const spellPickers = [];
  let pickerIdx = 0;

  const walkBucket = (node, gateKey, usageHint) => {
    if (!node) return;
    if (gateKey && gateKey !== "_") {
      if (gateKey.startsWith("s")) {
        const reqSlot = Number(gateKey.slice(1));
        if (maxSpellSlotLevel < reqSlot) return;
      } else if (/^\d+$/.test(gateKey)) {
        if (characterLevel < Number(gateKey)) return;
      }
    }

    if (Array.isArray(node)) {
      for (const item of node) {
        if (typeof item === "string") {
          const cleanId = item.split("#")[0].trim().toLowerCase();
          if (!fixedSpellIds.some((x) => x.id === cleanId)) {
            fixedSpellIds.push({ id: cleanId, usage: usageHint });
          }
        } else if (item && typeof item === "object" && item.choose) {
          const cnt = Number(item.count || 1);
          const pKey = `sp_${pickerIdx++}`;
          spellPickers.push({
            key: pKey,
            expr: item.choose,
            count: cnt,
            usage: usageHint,
            label: describeSpellExpr(item.choose, cnt),
          });
        }
      }
      return;
    }

    if (typeof node === "object") {
      for (const [k, v] of Object.entries(node)) {
        let nextUsage = usageHint;
        if (k === "ritual") nextUsage = "Ritual";
        else if (k === "will") nextUsage = "A voluntad";
        else if (k === "daily" || k === "rest") nextUsage = "1/Descanso";
        const nextGate = gateKey && gateKey !== "_" ? gateKey : k;
        walkBucket(v, nextGate, nextUsage);
      }
    }
  };

  for (const blk of activeBlocks) {
    if (blk.ability?.choose) {
      for (const ab of blk.ability.choose) abilitySet.add(ab);
    }
    walkBucket(blk.known, "_", "Conocido");
    walkBucket(blk.prepared, "_", "Siempre Preparado");
    walkBucket(blk.innate, "_", "Innato");
  }

  return {
    variantOptions,
    lockedVariant,
    activeVariant,
    abilityOptions: [...abilitySet],
    fixedSpellIds,
    spellPickers,
  };
}

/**
 * Builds nested choice descriptors ("opciones dentro de opciones") for Species, Feats, or Optional Features.
 */
export function buildEntityNestedChoices(entity, entityType, scopeKey, ctx) {
  const saved = ctx.subChoices?.[scopeKey] || {};
  const level = ctx.level || 1;
  const maxSlot = ctx.maxSpellSlotLevel || 0;

  let additionalSpellsSource = entity.additionalSpells || [];
  let lockedVariant = ctx.lockedVariant || "";

  if (entityType === "species") {
    const linName = ctx.speciesLineage || "";
    const linObj = (entity.lineages || []).find((l) => l.name === linName);
    additionalSpellsSource = linObj ? [linObj] : [];
  }

  const spExtract = extractSpellGrantsAndPickers(
    additionalSpellsSource,
    level,
    maxSlot,
    saved,
    lockedVariant
  );

  // Skill choices on Species or Feat
  const skillPickers = [];
  let skIdx = 0;
  for (const sp of entity.skillProficiencies || []) {
    if (sp.any) {
      skillPickers.push({
        key: `sk_${skIdx++}`,
        count: Number(sp.any),
        from: SKILLS.map((s) => s.key),
        label: `Elegir ${sp.any} Habilidad(es)`,
      });
    } else if (sp.choose) {
      const cnt = Number(sp.choose.count || 1);
      skillPickers.push({
        key: `sk_${skIdx++}`,
        count: cnt,
        from: (sp.choose.from || SKILLS.map((s) => s.key)).map((x) => x.toLowerCase()),
        label: `Elegir ${cnt} Habilidad(es)`,
      });
    }
  }

  // Skilled feat: skillToolLanguageProficiencies -> 3 skills/tools
  for (const stlp of entity.skillToolLanguageProficiencies || []) {
    for (const ch of stlp.choose || []) {
      const cnt = Number(ch.count || 3);
      skillPickers.push({
        key: `sk_${skIdx++}`,
        count: cnt,
        from: SKILLS.map((s) => s.key),
        label: `Elegir ${cnt} Habilidades (Skilled)`,
      });
    }
  }

  // Expertise choices on Feat (Skill Expert, Boon of Skill, Echoing Soul)
  let expertiseCount = 0;
  for (const ep of entity.expertise || []) {
    if (ep.anyProficientSkill) {
      expertiseCount += Number(ep.anyProficientSkill);
    }
  }

  // Tool choices on Feat (Crafter, Musician)
  let toolPicker = null;
  for (const tp of entity.toolProficiencies || []) {
    if (tp.choose && Array.isArray(tp.choose.from)) {
      toolPicker = {
        count: Number(tp.choose.count || 1),
        from: tp.choose.from.map((t) => t.replace(/\b\w/g, (c) => c.toUpperCase())),
        label: `Elegir ${tp.choose.count || 1} Herramientas de Artesano`,
      };
    } else if (tp.anyMusicalInstrument) {
      toolPicker = {
        count: Number(tp.anyMusicalInstrument),
        from: MUSICAL_INSTRUMENTS_2024,
        label: `Elegir ${tp.anyMusicalInstrument} Instrumentos Musicales`,
      };
    }
  }

  // Warlock cantrip-bound invocations (Agonizing Blast, Eldritch Spear, Repelling Blast)
  let cantripBind = false;
  if (
    entityType === "opt" &&
    ["Agonizing Blast", "Eldritch Spear", "Repelling Blast"].includes(entity.name)
  ) {
    cantripBind = true;
  }

  // Weapon Master feat (+1 Weapon Mastery)
  const grantsWeaponMastery = entityType === "feat" && entity.name === "Weapon Master";

  const hasInteractiveChoices =
    (spExtract.variantOptions.length > 0 && !spExtract.lockedVariant) ||
    spExtract.abilityOptions.length > 0 ||
    spExtract.spellPickers.length > 0 ||
    skillPickers.length > 0 ||
    expertiseCount > 0 ||
    Boolean(toolPicker) ||
    cantripBind ||
    grantsWeaponMastery;

  return {
    scopeKey,
    sourceTitle: ctx.sourceTitle || entity.name,
    entityName: entity.name,
    hasInteractiveChoices,
    ...spExtract,
    skillPickers,
    expertiseCount,
    toolPicker,
    cantripBind,
    grantsWeaponMastery,
  };
}

export function createBlankCharacter() {
  return {
    id: null,
    name: "Nuevo Aventurero",
    playerName: "",
    level: 1,
    alignment: "Neutral Good",
    deity: "",
    xp: 0,
    portraitUrl: "/api/portraits/file/companions/default-portrait.jpg",

    // Origins
    speciesId: "human|xphb",
    speciesSize: "M",
    speciesLineage: "",
    speciesAncestry: "",
    speciesSkillChoices: [],
    humanBonusOriginFeatId: "skilled|xphb",
    speciesBonusFeatId: "alert|phb",
    asiOriginMode: "bg2024", // "bg2024" (+2/+1 or +1/+1/+1) | "racial2014" (2014/HB racial ability bonuses)
    racialAsiChoices: {},
    languages: ["Common", "Elvish", "Draconic"],

    backgroundId: "soldier|xphb",
    bgBonusOriginFeatId: "alert|xphb",
    bgAsiMode: "2-1", // "2-1" or "1-1-1"
    bgAsiFreeUnlock: false,
    bgAsiBonuses: { str: 2, dex: 0, con: 1, int: 0, wis: 0, cha: 0 },

    // Class & Subclass
    classId: "fighter|xphb",
    subclassId: "",
    classSkillChoices: ["athletics", "perception"],
    expertiseSkills: [],
    weaponMasteries: ["Greatsword", "Longbow", "Shortsword"],

    // Dedicated Class Special Features (Fighting Styles, Invocations, Metamagic, Maneuvers, Orders)
    fightingStyleSlots: {
      "fs-cls-1-0": "defense|xphb",
    },
    optionalFeaturesByGroup: {
      // e.g. "EI": ["pact of the blade|xphb"], "MM": [...], "MV:B": [...]
    },
    invocationOriginFeats: [
      // Origin feat IDs chosen via Warlock's "Lessons of the First Ones"
    ],
    classSpecialChoices: {
      divineOrder: "", // "Protector" | "Thaumaturge"
      blessedStrikes: "", // "Divine Strike" | "Potent Spellcasting"
      primalOrder: "", // "Warden" | "Magus"
      elementalFury: "", // "Potent Spellcasting" | "Primal Strike"
    },

    // Legacy compat array
    optionalFeatureIds: [],

    // Ability Scores
    abilityMethod: "standard", // "standard", "pointbuy", "manual"
    baseAbilities: { str: 15, dex: 13, con: 14, int: 8, wis: 12, cha: 10 },
    hpManualOverride: null,

    // Progression Feats & ASIs keyed by slot id ("asi-4", "asi-6", ..., "eb-19-0")
    featSlots: {},
    bonusFeatIds: [],
    bonusFeatAsi: {},

    // Universal nested sub-choices ("opciones dentro de opciones") keyed by scopeKey
    subChoices: {},

    // Spells
    selectedCantripIds: [],
    preparedSpellIds: [],

    // Equipment & Coins
    equippedClassPack: "",
    equippedBgPack: "",
    coins: { cp: 0, sp: 0, ep: 0, gp: 15, pp: 0 },
    inventory: [
      { uid: "init-1", itemId: "chain mail|xphb", qty: 1, equipped: true, attuned: false },
      { uid: "init-2", itemId: "greatsword|xphb", qty: 1, equipped: true, attuned: false },
      { uid: "init-3", itemId: "longbow|xphb", qty: 1, equipped: true, attuned: false },
    ],

    // Biographical Details
    details: {
      age: "",
      height: "",
      weight: "",
      eyes: "",
      skin: "",
      hair: "",
      appearance: "",
      personality: "",
      ideals: "",
      bonds: "",
      flaws: "",
      backstory: "",
      notes: "",
    },
  };
}

export function abilityMod(score) {
  return Math.floor(((score || 10) - 10) / 2);
}

export function formatMod(mod) {
  return mod >= 0 ? `+${mod}` : `${mod}`;
}

export function getProficiencyBonus(level) {
  return Math.ceil(Math.max(1, Math.min(20, level || 1)) / 4) + 1;
}

/**
 * Normalizes a class's weaponMasteryProgression (whether stored as a 20-element array
 * or a 5e.tools threshold object like {"1": 3, "4": 4, "10": 5, "16": 6}) into a
 * 20-element array [lv1..lv20] + human-readable progression summary.
 */
export function resolveWeaponMasteryProgression(cls) {
  const zero = Array(20).fill(0);
  if (!cls) return { byLevel: zero, thresholds: [], summary: "" };

  const fallbackByName = {
    Barbarian: [2, 2, 2, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4],
    Fighter: [3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6],
    Paladin: Array(20).fill(2),
    Ranger: Array(20).fill(2),
    Rogue: Array(20).fill(2),
    "Death Knight": Array(20).fill(2),
    "Demon Hunter": Array(20).fill(2),
    Hunter: Array(20).fill(2),
    Warrior: [3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6],
  };

  let byLevel = zero;
  const raw = cls.weaponMasteryProgression;

  if (Array.isArray(raw) && raw.length === 20 && raw.some((v) => Number(v) > 0)) {
    byLevel = raw.map((v) => Number(v || 0));
  } else if (raw && typeof raw === "object" && !Array.isArray(raw) && Object.keys(raw).length > 0) {
    const pairs = Object.entries(raw)
      .map(([k, v]) => [Number(k), Number(v)])
      .filter(([k, v]) => k >= 1 && v > 0)
      .sort((a, b) => a[0] - b[0]);
    if (pairs.length > 0) {
      byLevel = [];
      let cur = 0;
      for (let lv = 1; lv <= 20; lv++) {
        for (const [tk, tv] of pairs) {
          if (lv >= tk) cur = tv;
        }
        byLevel.push(cur);
      }
    }
  } else if ((!cls.division || cls.division === "2024") && fallbackByName[cls.name]) {
    byLevel = [...fallbackByName[cls.name]];
  } else {
    const hasWmFeat = Object.values(cls.featuresByLevel || {}).some((arr) =>
      (arr || []).some((f) => (f.name || "").toLowerCase() === "weapon mastery")
    );
    if (hasWmFeat) byLevel = Array(20).fill(2);
  }

  const thresholds = [];
  let prev = 0;
  for (let i = 0; i < 20; i++) {
    if (byLevel[i] !== prev && byLevel[i] > 0) {
      thresholds.push({ level: i + 1, count: byLevel[i] });
      prev = byLevel[i];
    }
  }

  const summary =
    thresholds.length === 0
      ? ""
      : thresholds.length === 1
      ? `Nv. ${thresholds[0].level}+: ${thresholds[0].count} armas`
      : thresholds.map((t) => `Nv. ${t.level}: ${t.count}`).join(" · ");

  return { byLevel, thresholds, summary };
}

export function calcPointBuySpent(baseAbilities) {
  let total = 0;
  for (const ab of ABILITIES) {
    const val = Math.max(8, Math.min(15, Number(baseAbilities[ab.key] || 8)));
    total += POINT_BUY_COSTS[val] ?? 0;
  }
  return total;
}

/**
 * Fighting Style slots granted by Class (Fighter Lv1, Paladin Lv2, Ranger Lv2)
 * or Subclass (Champion Fighter Lv7 Additional Fighting Style).
 * Kept inside the Class tab so Fighting Styles are chosen right alongside Class features.
 */
export function buildFightingStyleSlots(cls, subclass, level) {
  if (!cls) return { unlocked: [], upcoming: [] };
  const unlocked = [];
  const upcoming = [];

  const scanProg = (fpList, originPrefix, originLabel) => {
    for (const fp of fpList || []) {
      const cats = fp.category || [];
      if (!cats.some((c) => c === "FS" || c.startsWith("FS:"))) continue;
      for (const [lvlStr, count] of Object.entries(fp.progression || {})) {
        const reqLvl = Number(lvlStr);
        for (let i = 0; i < Number(count); i++) {
          const item = {
            slotKey: `fs-${originPrefix}-${reqLvl}-${i}`,
            level: reqLvl,
            title: `${fp.name || "Estilo de Pelea"} (${originLabel} Nv. ${reqLvl})`,
            categories: cats,
          };
          if (reqLvl <= level) unlocked.push(item);
          else upcoming.push(item);
        }
      }
    }
  };

  scanProg(cls.featProgression, "cls", cls.name);
  if (subclass) {
    scanProg(subclass.featProgression, "sub", subclass.shortName || subclass.name);
  }

  unlocked.sort((a, b) => a.level - b.level);
  upcoming.sort((a, b) => a.level - b.level);
  return { unlocked, upcoming };
}

/**
 * Progression slots for General Feats / Ability Score Improvements (Lv 4, 6, 8, 10, 12, 14, 16)
 * and Epic Boons (Lv 19) shown in Step 3 (Abilities & Feats).
 */
export function buildFeatChoiceSlots(cls, level, hasFightingStyleFeature = false) {
  if (!cls) return [];
  const slots = [];

  const asiAllowedCategories = ["G", "O", "PPact", "D"];
  if (hasFightingStyleFeature) {
    asiAllowedCategories.push("FS");
  }

  for (const asiLvl of cls.asiLevels || []) {
    if (asiLvl <= level) {
      slots.push({
        slotKey: `asi-${asiLvl}`,
        level: asiLvl,
        title: `Mejora de Característica o Dote General (Nivel ${asiLvl})`,
        categories: asiAllowedCategories,
        allowAsi2: true,
      });
    }
  }

  // Level 19 Epic Boon
  for (const fp of cls.featProgression || []) {
    if (!(fp.category || []).includes("EB")) continue;
    for (const [lvlStr, count] of Object.entries(fp.progression || {})) {
      const reqLvl = Number(lvlStr);
      if (reqLvl <= level) {
        for (let i = 0; i < Number(count); i++) {
          slots.push({
            slotKey: `eb-${reqLvl}-${i}`,
            level: reqLvl,
            title: `Don Épico / Epic Boon (Nivel ${reqLvl})`,
            categories: ["EB", "G"],
            allowAsi2: true,
          });
        }
      }
    }
  }

  if (level >= 19 && !slots.some((s) => s.categories.includes("EB"))) {
    slots.push({
      slotKey: "eb-19-0",
      level: 19,
      title: "Don Épico / Epic Boon (Nivel 19)",
      categories: ["EB", "G"],
      allowAsi2: true,
    });
  }

  slots.sort((a, b) => a.level - b.level);
  return slots;
}

/**
 * Evaluates Class & Subclass Optional Feature Progressions with exact level limits:
 * - Warlock Eldritch Invocations (EI): [1, 3, 3, 3, 5, 5, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 10, 10, 10]
 * - Sorcerer Metamagic (MM): {2: 2, 10: 4, 17: 6}
 * - Battle Master Maneuvers (MV:B): {3: 3, 7: 5, 10: 7, 15: 9}
 * - Arcane Archer Arcane Shots (AS): {3: 2, 7: 3, 10: 4, 15: 5, 18: 6}
 */
export function buildOptionalFeatureGroups(cls, subclass, level) {
  if (!cls) return [];
  const groups = [];
  const labelsEs = {
    EI: "Invocaciones Sobrenaturales (Eldritch Invocations)",
    MM: "Opciones de Metamagia (Metamagic)",
    "MV:B": "Maniobras de Combate (Battle Master)",
    AS: "Disparos Arcanos (Arcane Shots)",
    "AS:V1-UA": "Disparos Arcanos (Arcane Shots)",
    "AS:V2-UA": "Disparos Arcanos (Arcane Shots)",
    AI: "Infusiones de Artífice (Artificer Infusions)",
    PB: "Don del Pacto (Pact Boon 2014)",
    "FS:F": "Estilo de Combate — Guerrero (2014)",
    "FS:P": "Estilo de Combate — Paladín (2014)",
    "FS:R": "Estilo de Combate — Explorador (2014)",
    "FS:B": "Estilo de Combate — Espadachín (2014)",
    RN: "Runas Gigantes (Rune Knight)",
    ED: "Disciplinas Elementales (Monje 2014)",
  };

  const processList = (progList, sourceLabel) => {
    for (const op of progList || []) {
      const fTypes = op.featureType || [];
      const groupKey = fTypes[0] || op.name;
      const prog = op.progression;
      let maxCount = 0;
      let unlockLevel = 1;
      let progressionSummary = "";

      if (Array.isArray(prog)) {
        maxCount = Number(prog[level - 1] || 0);
        const firstIdx = prog.findIndex((v) => Number(v) > 0);
        unlockLevel = firstIdx >= 0 ? firstIdx + 1 : 1;
        const changes = [];
        let prev = 0;
        for (let i = 0; i < prog.length; i++) {
          const val = Number(prog[i] || 0);
          if (val !== prev && val > 0) {
            changes.push(`Nv.${i + 1}: ${val}`);
            prev = val;
          }
        }
        progressionSummary = changes.join(" · ");
      } else if (prog && typeof prog === "object") {
        const thresholds = Object.entries(prog)
          .map(([lv, cnt]) => [Number(lv), Number(cnt)])
          .filter(([lv]) => !Number.isNaN(lv))
          .sort((a, b) => a[0] - b[0]);
        unlockLevel = thresholds[0]?.[0] || 1;
        for (const [lv, cnt] of thresholds) {
          if (level >= lv) maxCount = cnt;
        }
        progressionSummary = thresholds.map(([lv, cnt]) => `Nv.${lv}: ${cnt}`).join(" · ");
      }

      groups.push({
        groupKey,
        featureTypes: fTypes,
        title: labelsEs[groupKey] || `${op.name} (${sourceLabel})`,
        sourceLabel,
        unlockLevel,
        maxCount,
        unlocked: level >= unlockLevel && maxCount > 0,
        progressionSummary,
      });
    }
  };

  processList(cls.optionalfeatureProgression, cls.name);
  if (subclass) {
    processList(subclass.optionalfeatureProgression, subclass.shortName || subclass.name);
  }

  return groups;
}

export function checkOptionalFeaturePrereqs(opt, level, selectedIdsInGroup) {
  if (opt.minLevel > level) {
    return { ok: false, reason: `Requiere Nivel ${opt.minLevel}+` };
  }
  for (const reqId of opt.requiredOptionalFeatures || []) {
    if (!selectedIdsInGroup.includes(reqId)) {
      const nice = reqId.split("|")[0].replace(/\b\w/g, (c) => c.toUpperCase());
      return { ok: false, reason: `Requiere tener "${nice}"` };
    }
  }
  return { ok: true, reason: "" };
}

/**
 * Computes Expertise limits and Cleric/Druid Orders by class & level in D&D 2024.
 */
export function buildClassSpecialMetadata(cls, level) {
  if (!cls) return { expertiseMax: 0, expertisePool: null, extraClassSkills: 0, orders: [] };
  const is2024 = !cls.division || cls.division === "2024";
  const hasFeatureNamed = (needle) =>
    Object.entries(cls.featuresByLevel || {}).some(
      ([lv, arr]) => Number(lv) <= level && (arr || []).some((f) => (f.name || "").toLowerCase() === needle)
    );

  let expertiseMax = 0;
  let expertisePool = null; // null means any proficient skill
  let extraClassSkills = 0;
  const orders = [];

  if (cls.name === "Rogue") {
    expertiseMax = level >= 6 ? 4 : 2;
  } else if (cls.name === "Bard") {
    const expLvl1 = is2024 ? 2 : 3;
    const expLvl2 = is2024 ? 9 : 10;
    expertiseMax = level >= expLvl2 ? 4 : level >= expLvl1 ? 2 : 0;
  } else if (cls.name === "Ranger") {
    if (is2024) {
      expertiseMax = level >= 9 ? 3 : level >= 2 ? 1 : 0;
    } else if (hasFeatureNamed("deft explorer")) {
      expertiseMax = 1;
    }
  } else if (cls.name === "Wizard" && is2024 && level >= 2) {
    expertiseMax = 1;
    expertisePool = ["arcana", "history", "investigation", "medicine", "nature", "religion"];
  }

  if (cls.name === "Barbarian" && level >= 3 && (is2024 || hasFeatureNamed("primal knowledge"))) {
    extraClassSkills = 1;
  }

  if (cls.name === "Cleric" && is2024) {
    orders.push({
      key: "divineOrder",
      level: 1,
      title: "Orden Divina (Divine Order — Nivel 1)",
      options: [
        { id: "Protector", name: "Protector", desc: "Competencia con Armas Marciales y entrenamiento con Armadura Pesada." },
        { id: "Thaumaturge", name: "Thaumaturge", desc: "+1 Truco extra de Clérigo y sumas tu mod. de SAB (mín +1) a pruebas de Arcana y Religión." },
      ],
    });
    if (level >= 7) {
      orders.push({
        key: "blessedStrikes",
        level: 7,
        title: "Golpes Benditos (Blessed Strikes — Nivel 7)",
        options: [
          { id: "Divine Strike", name: "Divine Strike", desc: "1/turno al impactar con un arma infliges +1d8 de daño Radiante o Necrótico (2d8 en Nv. 14)." },
          { id: "Potent Spellcasting", name: "Potent Spellcasting", desc: "Sumas tu mod. de SAB al daño que infliges con cualquier Truco de Clérigo." },
        ],
      });
    }
  } else if (cls.name === "Druid" && is2024) {
    orders.push({
      key: "primalOrder",
      level: 1,
      title: "Orden Primigenia (Primal Order — Nivel 1)",
      options: [
        { id: "Warden", name: "Warden", desc: "Competencia con Armas Marciales y entrenamiento con Armadura Media." },
        { id: "Magus", name: "Magus", desc: "+1 Truco extra de Druida y sumas tu mod. de SAB (mín +1) a pruebas de Arcana y Naturaleza." },
      ],
    });
    if (level >= 7) {
      orders.push({
        key: "elementalFury",
        level: 7,
        title: "Furia Elemental (Elemental Fury — Nivel 7)",
        options: [
          { id: "Potent Spellcasting", name: "Potent Spellcasting", desc: "Sumas tu mod. de SAB al daño de tus Trucos de Druida." },
          { id: "Primal Strike", name: "Primal Strike", desc: "1/turno con arma o ataque de bestia infliges +1d8 Frío, Fuego, Relámpago o Trueno (2d8 en Nv. 15)." },
        ],
      });
    }
  }

  return { expertiseMax, expertisePool, extraClassSkills, orders };
}

export function resolveFeatRef(feats, rawFeatId) {
  if (!rawFeatId || rawFeatId.startsWith("anyfromcategory")) return null;
  const low = rawFeatId.toLowerCase();
  let direct = (feats || []).find((x) => x.id === low);
  if (direct) return { feat: direct, suffix: "" };
  if (low.includes(";")) {
    const [left, srcPart] = low.split("|");
    const [baseName, spec] = left.split(";").map((s) => s.trim());
    const baseId = `${baseName}|${srcPart || "xphb"}`;
    direct = (feats || []).find((x) => x.id === baseId);
    if (direct) return { feat: direct, suffix: spec ? ` (${spec[0].toUpperCase()}${spec.slice(1)})` : "" };
  }
  return null;
}

export function computeCharacterSheet(char, compendium) {
  const byId = (arr, id) => (arr || []).find((x) => x.id === (id || "").toLowerCase()) || null;

  const species = byId(compendium.species, char.speciesId);
  const background = byId(compendium.backgrounds, char.backgroundId);
  const cls = byId(compendium.classes, char.classId);
  const level = Math.max(1, Math.min(20, Number(char.level || 1)));
  const profBonus = getProficiencyBonus(level);

  const subclass =
    cls && level >= (cls.subclassLevel || 3)
      ? (cls.subclasses || []).find((s) => s.id === (char.subclassId || "").toLowerCase()) || null
      : null;

  // Class Fighting Style Slots & Optional Feature Groups
  const fsInfo = buildFightingStyleSlots(cls, subclass, level);
  const hasFightingStyleFeature = fsInfo.unlocked.length > 0;
  const optGroups = buildOptionalFeatureGroups(cls, subclass, level);
  const specialMeta = buildClassSpecialMetadata(cls, level);

  // Migrate legacy featSlots["fp-1-0"] or ["fs-1"] into fightingStyleSlots if needed
  const fsSelections = { ...(char.fightingStyleSlots || {}) };
  if (fsInfo.unlocked.length > 0 && !fsSelections[fsInfo.unlocked[0].slotKey]) {
    const legacyFs = char.featSlots?.["fs-1"]?.featId || char.featSlots?.["fp-1-0"]?.featId;
    if (legacyFs) fsSelections[fsInfo.unlocked[0].slotKey] = legacyFs;
  }

  // Gather active Optional Features respecting level & maxCount & prerequisites
  const resolvedOptGroups = [];
  const allActiveOptionalFeatures = [];
  const rawGroupsMap = { ...(char.optionalFeaturesByGroup || {}) };

  // Migrate legacy optionalFeatureIds if present
  if ((char.optionalFeatureIds || []).length > 0 && Object.keys(rawGroupsMap).length === 0 && optGroups.length > 0) {
    rawGroupsMap[optGroups[0].groupKey] = [...char.optionalFeatureIds];
  }

  for (const grp of optGroups) {
    const chosenRaw = (rawGroupsMap[grp.groupKey] || []).slice(0, grp.maxCount || 0);
    const validObjs = [];
    const seenPerId = {};
    for (const oid of chosenRaw) {
      const optObj = byId(compendium.optionalFeatures, oid);
      if (!optObj) continue;
      const chk = checkOptionalFeaturePrereqs(optObj, level, chosenRaw);
      if (chk.ok) {
        const occIdx = seenPerId[optObj.id] || 0;
        seenPerId[optObj.id] = occIdx + 1;
        const scopeKey = `opt:${grp.groupKey}:${optObj.id}:${occIdx}`;
        validObjs.push(optObj);
        allActiveOptionalFeatures.push({
          opt: optObj,
          groupTitle: grp.title,
          groupKey: grp.groupKey,
          occIdx,
          scopeKey,
        });
      }
    }
    resolvedOptGroups.push({
      ...grp,
      selectedIds: validObjs.map((o) => o.id),
      selectedObjects: validObjs,
    });
  }

  // Count how many times Warlock chose "Lessons of the First Ones"
  const lessonsCount = allActiveOptionalFeatures.filter(
    (x) => x.opt.id === "lessons of the first ones|xphb"
  ).length;

  // Gather all active Feats (deduplicating non-repeatable feats)
  const rawActiveFeats = [];
  if (background) {
    for (const fid of background.grantedFeats || []) {
      if (fid.startsWith("anyfromcategory")) {
        const reqCat = (fid.split(":")[1] || "o").toLowerCase();
        const fallbackId = reqCat === "ppact" ? "fey pact|dndbeyonddrops" : "alert|xphb";
        let picked = byId(compendium.feats, char.bgBonusOriginFeatId || fallbackId);
        if (!picked || picked.category.toLowerCase() !== reqCat) {
          picked = (compendium.feats || []).find((f) => f.category.toLowerCase() === reqCat) || picked;
        }
        if (picked) rawActiveFeats.push({ feat: picked, sourceLabel: `Trasfondo (${background.name})`, slotKey: "bg-origin" });
      } else {
        const resolved = resolveFeatRef(compendium.feats, fid);
        if (resolved) {
          let lockedVariant = "";
          if (resolved.feat.name === "Magic Initiate" && resolved.suffix) {
            const cleanSpec = resolved.suffix.replace(/[()]/g, "").trim();
            lockedVariant = `${cleanSpec} Spells`;
          }
          rawActiveFeats.push({
            feat: resolved.suffix ? { ...resolved.feat, name: `${resolved.feat.name}${resolved.suffix}` } : resolved.feat,
            baseFeat: resolved.feat,
            lockedVariant,
            sourceLabel: `Trasfondo (${background.name})`,
            slotKey: "bg-origin",
          });
        }
      }
    }
  }
  if (species?.grantsOriginFeat && char.humanBonusOriginFeatId) {
    const hf = byId(compendium.feats, char.humanBonusOriginFeatId);
    if (hf) rawActiveFeats.push({ feat: hf, sourceLabel: `Especie (${species.name})`, slotKey: "human-origin" });
  }
  if (species?.grantsAnyFeat && char.speciesBonusFeatId) {
    const sf = byId(compendium.feats, char.speciesBonusFeatId);
    if (sf) {
      const sfAsi = char.bonusFeatAsi?.[char.speciesBonusFeatId] || {};
      rawActiveFeats.push({ feat: sf, sourceLabel: `Especie (${species.name})`, slotKey: "species-any", asi: sfAsi });
    }
  }

  // Fighting Style feats chosen in Step 2 (Class)
  for (const fsSlot of fsInfo.unlocked) {
    const fid = fsSelections[fsSlot.slotKey];
    if (fid) {
      const f = byId(compendium.feats, fid);
      if (f && fsSlot.categories.includes(f.category)) {
        rawActiveFeats.push({ feat: f, sourceLabel: fsSlot.title, slotKey: fsSlot.slotKey });
      }
    }
  }

  // Origin feats granted by Warlock's Lessons of the First Ones
  for (let i = 0; i < lessonsCount; i++) {
    const lfid = char.invocationOriginFeats?.[i] || "skilled|xphb";
    const lf = byId(compendium.feats, lfid);
    if (lf) {
      rawActiveFeats.push({
        feat: lf,
        sourceLabel: `Invocación: Lessons of the First Ones #${i + 1}`,
        slotKey: `lessons-${i}`,
      });
    }
  }

  // Level 4+ ASI / General Feats & Level 19 Epic Boon
  const slotDefs = buildFeatChoiceSlots(cls, level, hasFightingStyleFeature);
  for (const sdef of slotDefs) {
    const choice = char.featSlots?.[sdef.slotKey];
    if (choice && choice.mode === "feat" && choice.featId) {
      const f = byId(compendium.feats, choice.featId);
      if (f) rawActiveFeats.push({ feat: f, sourceLabel: sdef.title, slotKey: sdef.slotKey, asi: choice.asi || {} });
    }
  }

  for (const bfid of char.bonusFeatIds || []) {
    const bf = byId(compendium.feats, bfid);
    if (bf) {
      const bAsi = char.bonusFeatAsi?.[bfid] || {};
      rawActiveFeats.push({ feat: bf, sourceLabel: "Dote Adicional", slotKey: `bonus-${bfid}`, asi: bAsi });
    }
  }

  const activeFeats = [];
  const seenNonRepeatableFeats = new Set();
  const duplicateFeatWarnings = [];
  for (const af of rawActiveFeats) {
    const baseObj = af.baseFeat || af.feat;
    const isRepeatable = Boolean(baseObj.repeatable) || baseObj.name.toLowerCase().startsWith("elemental adept") || baseObj.name === "Ability Score Improvement";
    const dedupKey = af.lockedVariant ? `${baseObj.id}|${af.lockedVariant}` : baseObj.id;
    if (!isRepeatable && seenNonRepeatableFeats.has(dedupKey)) {
      duplicateFeatWarnings.push(`Dote repetida omitida: "${af.feat.name}" (${af.sourceLabel})`);
      continue;
    }
    seenNonRepeatableFeats.add(dedupKey);
    activeFeats.push(af);
  }

  // Compute Ability Scores (supports both 2024 Background/Tasha +2/+1 and 2014/HB Racial ASI)
  const hasEpicBoon = activeFeats.some((af) => af.feat.category === "EB") || level >= 19;
  const maxAbilityCap = hasEpicBoon ? 30 : 20;
  const useRacial2014Asi =
    char.asiOriginMode === "racial2014" && Boolean(species?.racialAsi?.summary);

  const scores = {};
  const breakdown = {};
  for (const ab of ABILITIES) {
    const k = ab.key;
    const base = Number(char.baseAbilities?.[k] ?? 10);
    let bgBonus = 0;
    if (useRacial2014Asi) {
      bgBonus += Number(species?.racialAsi?.fixed?.[k] ?? 0);
      bgBonus += Number(char.racialAsiChoices?.[k] ?? 0);
    } else {
      bgBonus = Number(char.bgAsiBonuses?.[k] ?? 0);
    }
    let asiFeatBonus = 0;

    if (species?.grantsAnyFeat && char.speciesBonusFeatId) {
      const spf = byId(compendium.feats, char.speciesBonusFeatId);
      if (spf?.asiFixed?.[k]) asiFeatBonus += Number(spf.asiFixed[k]);
      asiFeatBonus += Number(char.bonusFeatAsi?.[char.speciesBonusFeatId]?.[k] ?? 0);
    }

    for (const sdef of slotDefs) {
      const ch = char.featSlots?.[sdef.slotKey];
      if (!ch) continue;
      if (ch.mode === "asi") {
        asiFeatBonus += Number(ch.asi?.[k] ?? 0);
      } else if (ch.mode === "feat" && ch.featId) {
        const f = byId(compendium.feats, ch.featId);
        if (f?.asiFixed?.[k]) {
          asiFeatBonus += Number(f.asiFixed[k]);
        }
        asiFeatBonus += Number(ch.asi?.[k] ?? 0);
      }
    }

    for (const bfid of char.bonusFeatIds || []) {
      const bf = byId(compendium.feats, bfid);
      if (!bf) continue;
      if (bf.asiFixed?.[k]) {
        asiFeatBonus += Number(bf.asiFixed[k]);
      }
      asiFeatBonus += Number(char.bonusFeatAsi?.[bfid]?.[k] ?? 0);
    }

    const total = Math.min(maxAbilityCap, base + bgBonus + asiFeatBonus);
    scores[k] = total;
    breakdown[k] = {
      base,
      bgBonus,
      asiFeatBonus,
      total,
      mod: abilityMod(total),
    };
  }

  // Saving Throws
  const saveProfs = new Set(cls?.savingThrows || []);
  for (const af of activeFeats) {
    if (af.feat.name.toLowerCase().startsWith("resilient") && af.asi) {
      for (const [ak, av] of Object.entries(af.asi)) {
        if (av > 0) saveProfs.add(ak);
      }
    }
  }

  // Magic item bonuses & deduplicated inventory aggregation
  let itemBonusAc = 0;
  let itemBonusSaves = 0;
  let itemBonusSpellAttack = 0;
  let attunedCount = 0;
  const resolvedInventory = [];
  const invMergeMap = new Map();

  for (const inv of char.inventory || []) {
    const item = byId(compendium.items, inv.itemId);
    if (!item) continue;
    const isEquipped = Boolean(inv.equipped);
    const isAttuned = Boolean(inv.attuned);
    const mergeKey = `${item.id}|${isEquipped ? 1 : 0}|${isAttuned ? 1 : 0}`;
    const qtyNum = Math.max(1, Number(inv.qty || 1));

    if (invMergeMap.has(mergeKey)) {
      const existing = invMergeMap.get(mergeKey);
      existing.qty += qtyNum;
      existing.totalWeight = Number((item.weight || 0) * existing.qty).toFixed(1);
      continue;
    }

    if (isAttuned) attunedCount++;
    const activeMagic = isEquipped && (!item.reqAttune || isAttuned);
    if (activeMagic) {
      if (!item.isArmor && !item.isShield && !item.isWeapon) {
        itemBonusAc += Number(item.bonusAc || 0);
      }
      itemBonusSaves += Number(item.bonusSavingThrow || 0);
      itemBonusSpellAttack += Number(item.bonusSpellAttack || 0);
    }
    const entryObj = {
      ...inv,
      qty: qtyNum,
      equipped: isEquipped,
      attuned: isAttuned,
      item,
      totalWeight: Number((item.weight || 0) * qtyNum).toFixed(1),
    };
    invMergeMap.set(mergeKey, entryObj);
    resolvedInventory.push(entryObj);
  }

  const savingThrows = {};
  for (const ab of ABILITIES) {
    const k = ab.key;
    const isProf = saveProfs.has(k);
    const val = breakdown[k].mod + (isProf ? profBonus : 0) + itemBonusSaves;
    savingThrows[k] = { proficient: isProf, total: val };
  }

  // Pre-compute max spell slot level so nested schemas (like Dragonmarks / Adept feats) know available slots
  const casterProgEarly = cls?.casterProgression || subclass?.casterProgression || null;
  let prelimMaxSlotLvl = 0;
  if (cls?.pactSlots) {
    prelimMaxSlotLvl = cls.pactSlots[level - 1]?.level || 0;
  } else if (cls?.spellSlots) {
    prelimMaxSlotLvl = (cls.spellSlots[level - 1] || []).reduce((acc, cnt, idx) => (cnt > 0 ? idx + 1 : acc), 0);
  } else if (casterProgEarly === "1/3") {
    prelimMaxSlotLvl = level >= 19 ? 4 : level >= 13 ? 3 : level >= 7 ? 2 : level >= 3 ? 1 : 0;
  }

  // Build Universal Nested Sub-Choice Schemas ("opciones dentro de opciones")
  const nestedSchemas = {};
  const subChoicesMap = char.subChoices || {};

  if (species) {
    nestedSchemas["species"] = buildEntityNestedChoices(species, "species", "species", {
      subChoices: subChoicesMap,
      level,
      maxSpellSlotLevel: prelimMaxSlotLvl,
      speciesLineage: char.speciesLineage,
      sourceTitle: `Especie: ${species.name}`,
    });
  }

  for (const af of activeFeats) {
    const fScope = `feat:${af.slotKey}`;
    nestedSchemas[fScope] = buildEntityNestedChoices(af.baseFeat || af.feat, "feat", fScope, {
      subChoices: subChoicesMap,
      level,
      maxSpellSlotLevel: prelimMaxSlotLvl,
      lockedVariant: af.lockedVariant || "",
      sourceTitle: af.feat.name,
    });
  }

  for (const ao of allActiveOptionalFeatures) {
    nestedSchemas[ao.scopeKey] = buildEntityNestedChoices(ao.opt, "opt", ao.scopeKey, {
      subChoices: subChoicesMap,
      level,
      maxSpellSlotLevel: prelimMaxSlotLvl,
      sourceTitle: ao.opt.name,
    });
  }

  // Skills & Expertise (including nested choices!)
  const reqClassSkills = (cls?.skillChoice?.count || 2) + specialMeta.extraClassSkills;
  const proficientSkills = new Set();
  for (const sk of background?.skills || []) proficientSkills.add(sk.toLowerCase());
  for (const sk of (char.classSkillChoices || []).slice(0, reqClassSkills)) proficientSkills.add(sk.toLowerCase());
  for (const sk of char.speciesSkillChoices || []) proficientSkills.add(sk.toLowerCase());

  const featExpertise = new Set();
  for (const af of activeFeats) {
    for (const sp of af.feat.skillProficiencies || []) {
      for (const [k, v] of Object.entries(sp)) {
        if (v === true) proficientSkills.add(k.toLowerCase());
      }
    }
    for (const ep of af.feat.expertise || []) {
      for (const [k, v] of Object.entries(ep)) {
        if (v === true) featExpertise.add(k.toLowerCase());
      }
    }
  }

  // Apply nested skill, expertise, tool & granted spell choices from all active scopes
  const grantedToolsMap = new Map();
  for (const tl of background?.tools || []) {
    if (tl && !grantedToolsMap.has(tl.toLowerCase())) grantedToolsMap.set(tl.toLowerCase(), tl);
  }
  const grantedSpells = [];
  const grantedSpellsById = new Map();
  let bonusWeaponMasteryCount = 0;
  const nestedWarnings = [];

  const pushGrantedSpell = (spId, sourceLabel, usageLabel) => {
    const spObj = byId(compendium.spells, spId);
    if (!spObj) return;
    const normId = spObj.id.toLowerCase();
    if (grantedSpellsById.has(normId)) {
      const existing = grantedSpellsById.get(normId);
      if (sourceLabel && !existing.sourceLabel.includes(sourceLabel)) {
        existing.sourceLabel = `${existing.sourceLabel} · ${sourceLabel}`;
      }
      return;
    }
    const entry = { spell: spObj, sourceLabel: sourceLabel || "", usageLabel: usageLabel || "" };
    grantedSpellsById.set(normId, entry);
    grantedSpells.push(entry);
  };

  // Subclass automatic always-prepared spells
  if (subclass?.additionalSpells?.length) {
    const scSubSp = extractSpellGrantsAndPickers(subclass.additionalSpells, level, prelimMaxSlotLvl, {}, "");
    for (const fx of scSubSp.fixedSpellIds) {
      pushGrantedSpell(fx.id, `Subclase: ${subclass.shortName || subclass.name}`, fx.usage);
    }
  }

  for (const [sKey, schema] of Object.entries(nestedSchemas)) {
    const saved = subChoicesMap[sKey] || {};

    // Fixed spells from this entity
    for (const fx of schema.fixedSpellIds || []) {
      pushGrantedSpell(fx.id, schema.sourceTitle, fx.usage);
    }

    // Chosen spells from nested spellPickers (e.g. Pact of the Tome 3 cantrips + 2 Lv1 rituals!)
    for (const pk of schema.spellPickers || []) {
      const chosenArr = (saved.spells?.[pk.key] || []).filter(Boolean).slice(0, pk.count);
      for (const spId of chosenArr) {
        pushGrantedSpell(spId, schema.sourceTitle, pk.usage);
      }
      if (chosenArr.length < pk.count) {
        nestedWarnings.push(`${schema.entityName}: ${pk.label} (${chosenArr.length}/${pk.count})`);
      }
    }

    // Ability choice check
    if (schema.abilityOptions?.length > 0 && !saved.ability) {
      // Default gracefully to first option when computing, warn if unset
    }

    // Nested skill pickers
    for (const skPk of schema.skillPickers || []) {
      const chosenSk = (saved.skills?.[skPk.key] || []).filter(Boolean).slice(0, skPk.count);
      for (const sk of chosenSk) proficientSkills.add(sk.toLowerCase());
      if (chosenSk.length < skPk.count) {
        nestedWarnings.push(`${schema.entityName}: ${skPk.label} (${chosenSk.length}/${skPk.count})`);
      }
    }

    // Nested expertise pickers
    if (schema.expertiseCount > 0) {
      const chosenExp = (saved.expertise || []).filter(Boolean).slice(0, schema.expertiseCount);
      for (const ek of chosenExp) featExpertise.add(ek.toLowerCase());
      if (chosenExp.length < schema.expertiseCount) {
        nestedWarnings.push(`${schema.entityName}: Pericia (${chosenExp.length}/${schema.expertiseCount})`);
      }
    }

    // Nested tool pickers
    if (schema.toolPicker) {
      const chosenTools = (saved.tools || []).filter(Boolean).slice(0, schema.toolPicker.count);
      for (const tl of chosenTools) {
        if (tl && !grantedToolsMap.has(tl.toLowerCase())) grantedToolsMap.set(tl.toLowerCase(), tl);
      }
      if (chosenTools.length < schema.toolPicker.count) {
        nestedWarnings.push(`${schema.entityName}: ${schema.toolPicker.label} (${chosenTools.length}/${schema.toolPicker.count})`);
      }
    }

    // Cantrip binding (Agonizing Blast, Eldritch Spear, Repelling Blast)
    if (schema.cantripBind && !saved.boundCantrip) {
      nestedWarnings.push(`${schema.entityName}: elige el Truco de Brujo vinculado`);
    }

    // Weapon Master (+1 Weapon Mastery)
    if (schema.grantsWeaponMastery) {
      bonusWeaponMasteryCount += 1;
    }
  }

  const chosenClassExpertise = (char.expertiseSkills || [])
    .map((s) => s.toLowerCase())
    .filter((sk) => proficientSkills.has(sk) && (!specialMeta.expertisePool || specialMeta.expertisePool.includes(sk)))
    .slice(0, specialMeta.expertiseMax);

  const expertiseSet = new Set([...chosenClassExpertise, ...featExpertise]);

  const isJackOfAllTrades = cls?.name === "Bard" && level >= 2;
  const divineOrder = char.classSpecialChoices?.divineOrder || "";
  const primalOrder = char.classSpecialChoices?.primalOrder || "";
  const wisOrderBonus = Math.max(1, breakdown.wis.mod);

  const skillsComputed = {};
  for (const sk of SKILLS) {
    const isProf = proficientSkills.has(sk.key);
    const isExp = isProf && expertiseSet.has(sk.key);
    let bonus = breakdown[sk.ability].mod;
    if (isExp) bonus += profBonus * 2;
    else if (isProf) bonus += profBonus;
    else if (isJackOfAllTrades) bonus += Math.floor(profBonus / 2);

    // Cleric Thaumaturge (+WIS to Arcana & Religion) / Druid Magus (+WIS to Arcana & Nature)
    if (cls?.name === "Cleric" && divineOrder === "Thaumaturge" && (sk.key === "arcana" || sk.key === "religion")) {
      bonus += wisOrderBonus;
    }
    if (cls?.name === "Druid" && primalOrder === "Magus" && (sk.key === "arcana" || sk.key === "nature")) {
      bonus += wisOrderBonus;
    }

    skillsComputed[sk.key] = {
      ...sk,
      proficient: isProf,
      expertise: isExp,
      total: bonus,
    };
  }

  const passivePerception = 10 + (skillsComputed["perception"]?.total ?? breakdown.wis.mod);

  // Armor Class calculation
  const equippedArmor = resolvedInventory.find((i) => i.equipped && i.item.isArmor);
  const equippedShield = resolvedInventory.find((i) => i.equipped && i.item.isShield);
  const hasDefenseStyle =
    activeFeats.some((af) => af.feat.name === "Defense") ||
    allActiveOptionalFeatures.some((x) => x.opt.name === "Defense");
  const hasMediumArmorMaster = activeFeats.some((af) => af.feat.name === "Medium Armor Master");
  const infernalBulwarkEntry = activeFeats.find((af) => af.feat.name === "Infernal Bulwark");
  const hasArmorOfShadows = allActiveOptionalFeatures.some((x) => x.opt.name === "Armor of Shadows");
  const hasPactOfTheBlade =
    allActiveOptionalFeatures.some((x) => x.opt.name === "Pact of the Blade") ||
    subclass?.shortName === "Hexblade";
  const isWarforged = (species?.name || "").startsWith("Warforged");

  let ac = 10 + breakdown.dex.mod;
  let acFormula = "10 + DES";

  if (equippedArmor) {
    const baseAc = Number(equippedArmor.item.ac || 11) + Number(equippedArmor.item.bonusAc || 0);
    const aType = equippedArmor.item.armorType;
    if (aType === "Light") {
      ac = baseAc + breakdown.dex.mod;
      acFormula = `${equippedArmor.item.name} (${baseAc} + DES)`;
    } else if (aType === "Medium") {
      const maxDex = hasMediumArmorMaster && scores.dex >= 16 ? 3 : 2;
      ac = baseAc + Math.min(maxDex, breakdown.dex.mod);
      acFormula = `${equippedArmor.item.name} (${baseAc} + máx ${maxDex} DES)`;
    } else {
      ac = baseAc;
      acFormula = `${equippedArmor.item.name} (${baseAc})`;
    }
    if (hasDefenseStyle) {
      ac += 1;
      acFormula += " +1 Defensa";
    }
  } else {
    // Evaluate all applicable Unarmored AC formulas and pick the highest
    const tryUnarmored = (candidateAc, label) => {
      if (candidateAc > ac) {
        ac = candidateAc;
        acFormula = label;
      }
    };

    if (hasArmorOfShadows) {
      tryUnarmored(13 + breakdown.dex.mod, "Armor of Shadows (13 + DES)");
    }
    if (cls?.name === "Barbarian") {
      tryUnarmored(10 + breakdown.dex.mod + breakdown.con.mod, "Defensa sin Armadura (10 + DES + CON)");
    }
    if (cls?.name === "Monk" && !equippedShield) {
      tryUnarmored(10 + breakdown.dex.mod + breakdown.wis.mod, "Defensa sin Armadura (10 + DES + SAB)");
    }
    if (subclass?.name === "College of Dance" && level >= 3 && !equippedShield) {
      tryUnarmored(10 + breakdown.dex.mod + breakdown.cha.mod, "Dazzling Footwork (10 + DES + CAR)");
    }
    if (subclass?.name === "Draconic Sorcery" && level >= 3) {
      tryUnarmored(10 + breakdown.dex.mod + breakdown.cha.mod, "Resiliencia Dracónica (10 + DES + CAR)");
    }
    if (subclass?.name === "Oath of the Noble Genies" && level >= 3) {
      tryUnarmored(10 + breakdown.dex.mod + breakdown.cha.mod, "Genies' Splendor (10 + DES + CAR)");
    }
    if (infernalBulwarkEntry && !equippedShield) {
      const ibAsi = infernalBulwarkEntry.asi || {};
      let chosenKey = "";
      if (ibAsi.con > 0) chosenKey = "con";
      else if (ibAsi.cha > 0) chosenKey = "cha";
      else chosenKey = breakdown.con.mod >= breakdown.cha.mod ? "con" : "cha";
      const chosenShort = chosenKey === "con" ? "CON" : "CAR";
      tryUnarmored(
        10 + breakdown.dex.mod + breakdown[chosenKey].mod,
        `Infernal Bulwark (10 + DES + ${chosenShort})`
      );
    }
  }

  if (equippedShield) {
    const shBonus = 2 + Number(equippedShield.item.bonusAc || 0);
    ac += shBonus;
    acFormula += ` + Escudo (+${shBonus})`;
  }

  if (isWarforged) {
    ac += 1;
    acFormula += " +1 Warforged";
  }

  if (itemBonusAc !== 0) {
    ac += itemBonusAc;
    acFormula += ` + Objetos (+${itemBonusAc})`;
  }

  // Hit Points (2024 rules)
  const hd = Number(cls?.hd || 8);
  const avgPerLvl = Math.floor(hd / 2) + 1;
  let maxHp = hd + breakdown.con.mod + (level - 1) * (avgPerLvl + breakdown.con.mod);

  if (species?.name === "Dwarf") maxHp += level;
  if (activeFeats.some((af) => af.feat.name === "Tough")) maxHp += level * 2;
  if (subclass?.name === "Draconic Sorcery" && level >= 3) maxHp += level;
  maxHp = Math.max(level, maxHp);
  if (char.hpManualOverride && Number(char.hpManualOverride) > 0) {
    maxHp = Number(char.hpManualOverride);
  }

  // Speed & Initiative
  let speed = Number(species?.speed || 30);
  if (species?.name === "Elf" && char.speciesLineage === "Wood Elf") speed = 35;
  if (cls?.name === "Barbarian" && level >= 5 && equippedArmor?.item.armorType !== "Heavy") speed += 10;
  if (cls?.name === "Monk" && level >= 2 && !equippedArmor && !equippedShield) {
    if (level >= 18) speed += 30;
    else if (level >= 14) speed += 25;
    else if (level >= 10) speed += 20;
    else if (level >= 6) speed += 15;
    else speed += 10;
  }
  if (activeFeats.some((af) => af.feat.name === "Speedy")) speed += 10;
  if (activeFeats.some((af) => af.feat.name === "Boon of Speed")) speed += 30;

  let initiative = breakdown.dex.mod;
  const hasAlert = activeFeats.some((af) => af.feat.name === "Alert");
  if (hasAlert) {
    initiative += profBonus;
  } else if (isJackOfAllTrades) {
    initiative += Math.floor(profBonus / 2);
  }
  if (subclass?.name === "Gloom Stalker" && level >= 3) {
    initiative += Math.max(0, breakdown.wis.mod);
  }

  // Weapon Masteries (2024 Class Progression + Bonus Feats + Proficiency Filtering)
  const wmProg = resolveWeaponMasteryProgression(cls);
  const classMasteries = wmProg.byLevel[level - 1] || 0;
  const maxMasteries = classMasteries + bonusWeaponMasteryCount;

  const hasMartialWeaponFeat = activeFeats.some((af) =>
    (af.feat.name || "").toLowerCase().includes("martial weapon training")
  );
  const hasSubclassMartial =
    subclass &&
    ["College of Valor", "War Domain", "Battle Smith", "Armorer", "Path of the World Tree"].includes(subclass.name);
  const clsWeaponProfsLow = (cls?.weaponProficiencies || []).map((p) => p.toLowerCase());
  const hasFullMartialProf =
    clsWeaponProfsLow.includes("martial") ||
    ["Barbarian", "Fighter", "Paladin", "Ranger", "Death Knight", "Demon Hunter", "Hunter", "Warrior"].includes(
      cls?.name || ""
    ) ||
    (cls?.name === "Cleric" && divineOrder === "Protector") ||
    (cls?.name === "Druid" && primalOrder === "Warden") ||
    hasPactOfTheBlade ||
    hasSubclassMartial ||
    hasMartialWeaponFeat;

  let wmRestrictionNote = "Armas Simples y Marciales con propiedad de Maestría";
  const seenWmNames = new Set();
  const eligibleMasteryWeapons = (compendium.items || [])
    .filter((w) => {
      if (!w.isWeapon || w.isMagic || !w.mastery || w.mastery.length === 0 || w.source === "XDMG") return false;
      const wCat = (w.weaponCategory || "simple").toLowerCase();
      const props = w.properties || [];

      // Barbarian 2024 XPHB: Simple or Martial Melee weapons (unless Weapon Master feat adds ranged option)
      if (cls?.name === "Barbarian" && bonusWeaponMasteryCount === 0) {
        wmRestrictionNote = "Bárbaro 2024: Armas Cuerpo a Cuerpo Simples o Marciales";
        if (w.isRanged) return false;
        return true;
      }

      if (hasFullMartialProf) {
        wmRestrictionNote = "Armas Simples y Marciales con propiedad de Maestría";
        return true;
      }

      if (cls?.name === "Rogue") {
        wmRestrictionNote = "Pícaro 2024: Armas Simples y Armas Marciales con Finesse o Light";
        return wCat === "simple" || props.includes("Finesse") || props.includes("Light");
      }

      if (cls?.name === "Monk") {
        wmRestrictionNote = "Monje 2024: Armas Simples y Armas Marciales con Light";
        return wCat === "simple" || props.includes("Light");
      }

      wmRestrictionNote = "Armas con las que tienes competencia (Armas Simples)";
      return wCat === "simple";
    })
    .sort((a, b) => {
      const srcA = a.source === "XPHB" ? 0 : 1;
      const srcB = b.source === "XPHB" ? 0 : 1;
      if (srcA !== srcB) return srcA - srcB;
      const catA = (a.weaponCategory || "simple") === "simple" ? 0 : 1;
      const catB = (b.weaponCategory || "simple") === "simple" ? 0 : 1;
      if (catA !== catB) return catA - catB;
      if (Boolean(a.isRanged) !== Boolean(b.isRanged)) return a.isRanged ? 1 : -1;
      return a.name.localeCompare(b.name);
    })
    .filter((w) => {
      const k = w.name.toLowerCase();
      if (seenWmNames.has(k)) return false;
      seenWmNames.add(k);
      return true;
    });

  const eligibleWmNameSet = new Set(eligibleMasteryWeapons.map((w) => w.name.toLowerCase()));
  const activeMasteries = [];
  for (const mName of char.weaponMasteries || []) {
    if (!mName) continue;
    const cleanM = String(mName).trim();
    if (
      eligibleWmNameSet.has(cleanM.toLowerCase()) &&
      !activeMasteries.some((x) => x.toLowerCase() === cleanM.toLowerCase()) &&
      activeMasteries.length < maxMasteries
    ) {
      const canonical = eligibleMasteryWeapons.find((w) => w.name.toLowerCase() === cleanM.toLowerCase())?.name || cleanM;
      activeMasteries.push(canonical);
    }
  }

  const weaponMasteryInfo = {
    unlocked: maxMasteries > 0,
    classCount: classMasteries,
    bonusCount: bonusWeaponMasteryCount,
    maxCount: maxMasteries,
    progressionSummary: wmProg.summary,
    thresholds: wmProg.thresholds,
    restrictionNote: wmRestrictionNote,
    eligibleWeapons: eligibleMasteryWeapons,
  };

  // Equipped Weapon Attacks
  const hasDueling =
    activeFeats.some((af) => af.feat.name === "Dueling") ||
    allActiveOptionalFeatures.some((x) => x.opt.name === "Dueling");
  const hasArchery =
    activeFeats.some((af) => af.feat.name === "Archery") ||
    allActiveOptionalFeatures.some((x) => x.opt.name === "Archery");
  const meleeEquippedWeapons = resolvedInventory.filter((i) => i.equipped && i.item.isWeapon && !i.item.isRanged);

  const attacks = resolvedInventory
    .filter((i) => i.equipped && i.item.isWeapon)
    .map((inv) => {
      const w = inv.item;
      const isFinesse = (w.properties || []).includes("Finesse");
      let abKey = w.isRanged || (isFinesse && breakdown.dex.mod > breakdown.str.mod) ? "dex" : "str";
      if (!w.isRanged && hasPactOfTheBlade && breakdown.cha.mod > breakdown[abKey].mod) {
        abKey = "cha";
      }
      const abMod = breakdown[abKey].mod;
      const magicBonus = Number(w.bonusWeapon || 0);
      let toHit = abMod + profBonus + magicBonus;
      if (w.isRanged && hasArchery) toHit += 2;

      let dmgBonus = abMod + magicBonus;
      if (
        hasDueling &&
        !w.isRanged &&
        !(w.properties || []).includes("Two-Handed") &&
        meleeEquippedWeapons.length === 1
      ) {
        dmgBonus += 2;
      }

      const masteryName = (w.mastery || [])[0] || "";
      const hasMasteryActive =
        maxMasteries > 0 &&
        (activeMasteries.some((m) => w.name.toLowerCase().includes(m.toLowerCase())) ||
          activeMasteries.includes(w.name));

      const dmgBonusStr = dmgBonus === 0 ? "" : dmgBonus > 0 ? `+${dmgBonus}` : `${dmgBonus}`;
      return {
        name: w.name,
        ability: abKey.toUpperCase(),
        toHit: formatMod(toHit),
        damage: `${w.dmg1 || "1d4"}${dmgBonusStr} ${w.dmgType || ""}`.trim(),
        range: w.range || "5 ft.",
        properties: (w.properties || []).join(", "),
        mastery: masteryName,
        masteryUnlocked: hasMasteryActive,
      };
    });

  // Spellcasting computation
  const casterProg = cls?.casterProgression || subclass?.casterProgression || null;
  const spellAbility = cls?.spellcastingAbility || subclass?.spellcastingAbility || null;
  let spellcasting = null;

  if (casterProg && spellAbility) {
    const spMod = breakdown[spellAbility]?.mod ?? 0;
    const cantripArr = cls?.cantripProgression || subclass?.cantripProgression || [];
    const prepArr = cls?.preparedSpellsProgression || subclass?.preparedSpellsProgression || [];
    const prepFormula = cls?.preparedSpellsFormula || subclass?.preparedSpellsFormula || "";
    let maxCantrips = cantripArr[level - 1] || 0;
    if (cls?.name === "Cleric" && divineOrder === "Thaumaturge") maxCantrips += 1;
    if (cls?.name === "Druid" && primalOrder === "Magus") maxCantrips += 1;

    let maxPrepared = prepArr[level - 1] || 0;
    if (!maxPrepared && prepFormula) {
      const halfMatch = String(prepFormula).includes("/ 2");
      const lvlBase = halfMatch ? Math.floor(level / 2) : level;
      maxPrepared = Math.max(1, lvlBase + spMod);
    }

    let slots = [];
    let pact = null;
    if (cls?.pactSlots || subclass?.pactSlots) {
      const pArr = cls?.pactSlots || subclass?.pactSlots;
      pact = pArr[level - 1];
    } else if (cls?.spellSlots || subclass?.spellSlots) {
      const sArr = cls?.spellSlots || subclass?.spellSlots;
      slots = sArr[level - 1] || [];
    } else if (casterProg === "1/3") {
      const thirdTable = [
        [0, 0, 0, 0], [0, 0, 0, 0], [2, 0, 0, 0], [3, 0, 0, 0], [3, 0, 0, 0],
        [3, 0, 0, 0], [4, 2, 0, 0], [4, 2, 0, 0], [4, 2, 0, 0], [4, 3, 0, 0],
        [4, 3, 0, 0], [4, 3, 0, 0], [4, 3, 2, 0], [4, 3, 2, 0], [4, 3, 2, 0],
        [4, 3, 3, 0], [4, 3, 3, 0], [4, 3, 3, 0], [4, 3, 3, 1], [4, 3, 3, 1],
      ];
      slots = thirdTable[level - 1] || [];
    }

    const maxSpellLevel = pact
      ? pact.level
      : slots.reduce((acc, count, idx) => (count > 0 ? idx + 1 : acc), 0);

    spellcasting = {
      casterProgression: casterProg,
      ability: spellAbility,
      abilityShort: ABILITIES.find((a) => a.key === spellAbility)?.short || spellAbility.toUpperCase(),
      saveDc: 8 + profBonus + spMod + itemBonusSpellAttack,
      attackBonus: formatMod(profBonus + spMod + itemBonusSpellAttack),
      maxCantrips,
      maxPrepared,
      maxSpellLevel,
      slots,
      pact,
      spellListClass:
        subclass?.name === "Eldritch Knight" || subclass?.name === "Arcane Trickster" || subclass?.shortName === "Profane Soul"
          ? (subclass?.shortName === "Profane Soul" ? "Warlock" : "Wizard")
          : cls?.name || "",
    };
  }

  // Unlocked Class & Subclass Features up to current level (deduplicated & free of empty placeholders)
  const unlockedFeatures = [];
  const featureByNameMap = new Map();
  const skipOptionCatalogNames = new Set([
    "eldritch invocation options",
    "metamagic options",
    "maneuver options",
    "arcane shot options",
  ]);

  if (cls) {
    for (let lv = 1; lv <= level; lv++) {
      const cfs = cls.featuresByLevel?.[String(lv)] || [];
      for (const cf of cfs) {
        if (cf.gainSubclassFeature) {
          if (subclass) {
            const scFeatsAtLvl = (subclass.features || []).filter((sf) => sf.level === lv);
            for (const sf of scFeatsAtLvl) {
              const sfKey = `sub:${sf.name.toLowerCase()}`;
              const sfJson = JSON.stringify(sf.entries || []);
              if (featureByNameMap.has(sfKey)) {
                const prev = featureByNameMap.get(sfKey);
                if (prev._rawJson !== sfJson) {
                  prev.entries = [...(prev.entries || []), ...(sf.entries || [])];
                  prev._rawJson = JSON.stringify(prev.entries);
                }
                continue;
              }
              const obj = {
                name: sf.name,
                level: lv,
                origin: `Subclase: ${subclass.shortName || subclass.name}`,
                source: sf.source,
                entries: sf.entries,
                _rawJson: sfJson,
              };
              featureByNameMap.set(sfKey, obj);
              unlockedFeatures.push(obj);
            }
          }
          // If no subclass chosen yet, skip generic "Warlock Subclass" / "Subclass Feature" placeholders
          continue;
        }

        const lowName = (cf.name || "").trim().toLowerCase();
        if (!lowName || skipOptionCatalogNames.has(lowName)) continue;

        // Omit generic "Ability Score Improvement" / "Epic Boon" / "Fighting Style" slot boilerplate
        // when the character's chosen Feats / ASI / Fighting Style are already represented,
        // or keep at most a single consolidated entry if ASI mode is used.
        if (lowName === "ability score improvement" || lowName === "epic boon") {
          continue;
        }

        const clsKey = `cls:${lowName}`;
        const curJson = JSON.stringify(cf.entries || []);
        if (featureByNameMap.has(clsKey)) {
          const prev = featureByNameMap.get(clsKey);
          // Verbatim repeated scaling features in 5e.tools (Action Surge, Indomitable, Metamagic): keep single entry
          if (prev._rawJson === curJson) {
            prev.origin = `Clase: ${cls.name} (Nv. ${prev.level} / ${lv})`;
          } else {
            // Distinct additional tier text (e.g. Mystic Arcanum Lv 11/13/15/17, Improved Brutal Strike Lv 13/17)
            prev.entries = [
              ...(prev.entries || []),
              { type: "entries", name: `Nivel ${lv}`, entries: cf.entries || [] },
            ];
            prev.origin = `Clase: ${cls.name} (Nv. ${prev.level}+)`;
            prev._rawJson = JSON.stringify(prev.entries);
          }
          continue;
        }

        const obj = {
          name: cf.name,
          level: lv,
          origin: `Clase: ${cls.name}`,
          source: cf.source,
          entries: cf.entries,
          _rawJson: curJson,
        };
        featureByNameMap.set(clsKey, obj);
        unlockedFeatures.push(obj);
      }
    }
  }
  for (const uf of unlockedFeatures) {
    delete uf._rawJson;
  }

  // Validation / Pending Decisions Check
  const warnings = [];
  if (!species) warnings.push("Selecciona una Especie");
  if (!background) warnings.push("Selecciona un Trasfondo");
  if (!cls) warnings.push("Selecciona una Clase");
  if (cls && level >= (cls.subclassLevel || 3) && !subclass) {
    warnings.push(`Elige ${cls.subclassTitle || "Subclase"} (Nv ${cls.subclassLevel || 3})`);
  }
  const bgPointsSum = Object.values(char.bgAsiBonuses || {}).reduce((a, b) => a + Number(b || 0), 0);
  if (bgPointsSum !== 3) {
    warnings.push(`Trasfondo: asigna 3 puntos de característica (${bgPointsSum}/3)`);
  }
  if ((char.classSkillChoices || []).slice(0, reqClassSkills).length < reqClassSkills) {
    warnings.push(`Habilidades de Clase: ${(char.classSkillChoices || []).length}/${reqClassSkills}`);
  }
  if (specialMeta.expertiseMax > 0 && chosenClassExpertise.length < specialMeta.expertiseMax) {
    warnings.push(`Pericia (Expertise): ${chosenClassExpertise.length}/${specialMeta.expertiseMax}`);
  }
  for (const ord of specialMeta.orders) {
    if (!char.classSpecialChoices?.[ord.key]) {
      warnings.push(`Pendiente: ${ord.title}`);
    }
  }
  for (const fsSlot of fsInfo.unlocked) {
    if (!fsSelections[fsSlot.slotKey]) {
      warnings.push(`Pendiente: ${fsSlot.title}`);
    }
  }
  for (const grp of resolvedOptGroups) {
    if (grp.unlocked && grp.selectedIds.length < grp.maxCount) {
      warnings.push(`${grp.title}: ${grp.selectedIds.length}/${grp.maxCount}`);
    }
  }
  if (maxMasteries > 0 && activeMasteries.length < maxMasteries) {
    warnings.push(`Maestrías de Arma: ${activeMasteries.length}/${maxMasteries}`);
  }
  for (const sdef of slotDefs) {
    const ch = char.featSlots?.[sdef.slotKey];
    if (!ch || (ch.mode === "feat" && !ch.featId)) {
      warnings.push(`Pendiente: ${sdef.title}`);
    } else if (ch.mode === "asi") {
      const sum = Object.values(ch.asi || {}).reduce((a, b) => a + Number(b || 0), 0);
      if (sum < 2) warnings.push(`Asigna +2 puntos en ${sdef.title}`);
    }
  }
  for (const nw of nestedWarnings) {
    warnings.push(nw);
  }
  for (const dw of duplicateFeatWarnings) {
    warnings.push(dw);
  }

  const totalWeight = resolvedInventory.reduce((acc, i) => acc + Number(i.totalWeight || 0), 0);
  const carryCapacity = scores.str * 15;

  return {
    level,
    profBonus,
    species,
    background,
    cls,
    subclass,
    scores,
    breakdown,
    savingThrows,
    skills: skillsComputed,
    proficientSkills: [...proficientSkills],
    reqClassSkills,
    chosenClassExpertise,
    specialMeta,
    fightingStyleInfo: fsInfo,
    fightingStyleSelections: fsSelections,
    optionalFeatureGroups: resolvedOptGroups,
    activeOptionalFeatures: allActiveOptionalFeatures,
    lessonsCount,
    nestedSchemas,
    grantedSpells,
    grantedTools: [...grantedToolsMap.values()],
    passivePerception,
    ac,
    acFormula,
    maxHp,
    hd,
    speed,
    initiative,
    activeFeats,
    slotDefs,
    maxMasteries,
    activeMasteries,
    weaponMasteryInfo,
    attacks,
    spellcasting,
    unlockedFeatures,
    inventory: resolvedInventory,
    attunedCount,
    totalWeight: Number(totalWeight.toFixed(1)),
    carryCapacity,
    warnings,
  };
}
