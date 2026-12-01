/**
 * 5e.tools Rich Entry & Inline Tag Renderer for Aurora 2024.
 * Renders nested entries, tables, lists, insets, and clickable {@spell}, {@item}, {@feat} cross-references.
 */

const TAG_REGEX = /\{@([a-zA-Z0-9_]+)\s+([^{}]+)\}/g;

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function stripTagsPlain(text) {
  if (!text) return "";
  let cur = String(text);
  let prev = null;
  while (cur !== prev) {
    prev = cur;
    cur = cur.replace(TAG_REGEX, (_, rawTag, body) => {
      const tag = rawTag.toLowerCase();
      const parts = body.split("|");
      if (tag === "dc") return `CD ${parts[0]}`;
      if (tag === "hit") {
        const v = parts[0].trim();
        return v.startsWith("+") || v.startsWith("-") ? v : `+${v}`;
      }
      if (tag === "scaledice" || tag === "scaledamage") {
        return parts.length >= 3 ? parts[parts.length - 1] : parts[0];
      }
      if (parts.length >= 3 && parts[2].trim()) return parts[2].trim();
      return parts[0].trim();
    });
  }
  return cur;
}

export function renderInline5e(text) {
  if (!text) return "";
  const safe = escapeHtml(String(text));
  let cur = safe;
  let prev = null;
  let guard = 0;

  while (cur !== prev && guard < 8) {
    prev = cur;
    guard++;
    cur = cur.replace(TAG_REGEX, (_, rawTag, body) => {
      const tag = rawTag.toLowerCase();
      const parts = body.split("|");
      const name = parts[0]?.trim() || "";
      const src = (parts[1]?.trim() || "XPHB").toUpperCase();
      const display = (parts.length >= 3 && parts[2].trim()) ? parts[2].trim() : name;

      if (tag === "b" || tag === "bold") return `<strong>${display}</strong>`;
      if (tag === "i" || tag === "italic") return `<em>${display}</em>`;
      if (tag === "dc") return `<span class="tag-pill tag-dc">DC ${name}</span>`;
      if (tag === "hit") {
        const v = name.startsWith("+") || name.startsWith("-") ? name : `+${name}`;
        return `<span class="tag-pill tag-roll">${v}</span>`;
      }
      if (tag === "dice" || tag === "damage" || tag === "d20" || tag === "scaledice" || tag === "scaledamage") {
        const rollLabel = (tag === "scaledice" || tag === "scaledamage") && parts.length >= 3
          ? parts[parts.length - 1]
          : display;
        return `<span class="tag-pill tag-dice">${rollLabel}</span>`;
      }
      if (tag === "spell") {
        return `<button type="button" class="ref-link ref-spell" data-ref-type="spell" data-ref-name="${name}" data-ref-src="${src}">${display}</button>`;
      }
      if (tag === "item") {
        return `<button type="button" class="ref-link ref-item" data-ref-type="item" data-ref-name="${name}" data-ref-src="${src}">${display}</button>`;
      }
      if (tag === "feat") {
        return `<button type="button" class="ref-link ref-feat" data-ref-type="feat" data-ref-name="${name}" data-ref-src="${src}">${display}</button>`;
      }
      if (tag === "condition" || tag === "status" || tag === "variantrule" || tag === "action" || tag === "sense" || tag === "skill" || tag === "itemmastery") {
        return `<span class="tag-rule">${display}</span>`;
      }
      return `<span class="tag-generic">${display}</span>`;
    });
  }

  return cur;
}

export function renderEntries(entries, depth = 0) {
  if (!entries) return "";
  if (typeof entries === "string") {
    return `<p class="entry-p">${renderInline5e(entries)}</p>`;
  }
  if (Array.isArray(entries)) {
    return entries.map((e) => renderEntries(e, depth)).join("");
  }
  if (typeof entries !== "object") {
    return `<p class="entry-p">${escapeHtml(String(entries))}</p>`;
  }

  const type = entries.type || "entries";

  if (type === "entries" || type === "section") {
    const headingTag = depth === 0 ? "h4" : "h5";
    const titleHtml = entries.name
      ? `<${headingTag} class="entry-heading">${renderInline5e(entries.name)}</${headingTag}>`
      : "";
    return `<div class="entry-block depth-${Math.min(depth, 3)}">${titleHtml}${renderEntries(entries.entries, depth + 1)}</div>`;
  }

  if (type === "item" || type === "itemSub") {
    const label = entries.name ? `<strong class="entry-item-name">${renderInline5e(entries.name)}</strong> ` : "";
    const body = entries.entry
      ? renderInline5e(entries.entry)
      : renderEntries(entries.entries, depth + 1);
    return `<li class="entry-li">${label}${body}</li>`;
  }

  if (type === "list") {
    const itemsHtml = (entries.items || [])
      .map((it) => {
        if (typeof it === "string") {
          return `<li class="entry-li">${renderInline5e(it)}</li>`;
        }
        return renderEntries(it, depth + 1);
      })
      .join("");
    return `<ul class="entry-list">${itemsHtml}</ul>`;
  }

  if (type === "table") {
    const caption = entries.caption
      ? `<div class="entry-table-caption">${renderInline5e(entries.caption)}</div>`
      : "";
    const headers = (entries.colLabels || [])
      .map((h) => `<th>${renderInline5e(h)}</th>`)
      .join("");
    const rows = (entries.rows || [])
      .map((row) => {
        const cells = (Array.isArray(row) ? row : row.row || [])
          .map((cell) => {
            if (typeof cell === "object" && cell !== null) {
              if (cell.roll) {
                const r = cell.roll.exact ?? `${cell.roll.min}-${cell.roll.max}`;
                return `<td>${escapeHtml(String(r))}</td>`;
              }
              return `<td>${renderEntries(cell, depth + 1)}</td>`;
            }
            return `<td>${renderInline5e(String(cell))}</td>`;
          })
          .join("");
        return `<tr>${cells}</tr>`;
      })
      .join("");
    return `<div class="entry-table-wrap">${caption}<table class="entry-table">${headers ? `<thead><tr>${headers}</tr></thead>` : ""}<tbody>${rows}</tbody></table></div>`;
  }

  if (type === "inset" || type === "insetReadaloud" || type === "quote") {
    const title = entries.name ? `<div class="entry-inset-title">${renderInline5e(entries.name)}</div>` : "";
    return `<aside class="entry-inset">${title}${renderEntries(entries.entries, depth + 1)}</aside>`;
  }

  if (entries.entries) {
    const nameHtml = entries.name ? `<h5 class="entry-heading">${renderInline5e(entries.name)}</h5>` : "";
    return `<div class="entry-block">${nameHtml}${renderEntries(entries.entries, depth + 1)}</div>`;
  }

  return "";
}
