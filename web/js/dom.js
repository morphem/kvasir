/* DOM helpers shared by every panel: escaping, element creation, counters, sortable tables,
   motion and focus. Nothing here knows what the page is about, except the small HTML pieces
   several panels print the same way (role chips, the Copilot badge, a meter). */

import { credits } from "./format.js";
import { rolesForModel } from "./view.js";

export const $ = (sel) => document.querySelector(sel);

export const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );

export function tag(html) {
  const wrapper = document.createElement("template");
  wrapper.innerHTML = html.trim();
  return wrapper.content.firstElementChild;
}

export const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
export const scrollBehavior = () => (reducedMotion() ? "auto" : "smooth");

/* Run a re-render as one cross-fade, or plainly where that is not available or not wanted. A
   switch that comes before the last fade drew a frame cuts it, and the browser then rejects its
   `ready`: expected on a slow machine, so it is not an error. A render that
   throws still reports, through `updateCallbackDone`. */
export function crossFade(render) {
  if (document.startViewTransition && !reducedMotion()) document.startViewTransition(render).ready.catch(() => {});
  else render();
}

/* Move focus to an element that is not a control by nature (a region, a heading): it gets a
   programmatic tab stop only, so it never joins the tab order. */
export function focusRegion(el, { scroll = true } = {}) {
  if (!el) return;
  if (!el.hasAttribute("tabindex")) el.tabIndex = -1;
  el.focus({ preventScroll: true });
  if (scroll) el.scrollIntoView({ behavior: scrollBehavior(), block: "start" });
}

/* Run a re-render and give the keyboard its place back. A redraw replaces the focused control
   with an equal one, and the browser then drops focus to the page. The control is found again by
   its id or its data attributes, inside the nearest container with an id. */
export function keepFocus(render) {
  const was = document.activeElement;
  const selector = was && was !== document.body ? focusPath(was) : null;
  render();
  if (!selector || (document.activeElement && document.activeElement !== document.body)) return;
  document.querySelector(selector)?.focus({ preventScroll: true });
}

function focusPath(el) {
  if (el.id) return `#${CSS.escape(el.id)}`;
  const root = el.parentElement && el.parentElement.closest("[id]");
  const data = [...el.attributes].filter((a) => a.name.startsWith("data-"));
  if (!root || !data.length) return null;
  const attributes = data.map((a) => `[${a.name}="${CSS.escape(a.value)}"]`).join("");
  return `#${CSS.escape(root.id)} ${el.localName}${attributes}`;
}

/* Numbers that change on a switch count to their new value instead of snapping, so the eye
   can tell what moved. Remembered by key across re-renders; the first render just sets. */
const COUNTED = new Map();

function countTo(el, key, to, animate) {
  const from = COUNTED.get(key);
  COUNTED.set(key, to);
  if (!animate || from === undefined || from === to || to === null) {
    el.textContent = credits(to);
    return;
  }
  const start = performance.now();
  const span = 480;
  const step = (now) => {
    const t = Math.min(1, (now - start) / span);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = credits(from + (to - from) * eased);
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

export function runCounters(root, animate) {
  root.querySelectorAll("[data-count]").forEach((el) => {
    const value = el.dataset.value === "" ? null : Number(el.dataset.value);
    countTo(el, el.dataset.count, value, animate);
  });
}

/* A thin horizontal meter; the width is the fraction of the page's common scale. */
export function bar(fraction, tone) {
  const width = Math.max(2, Math.min(100, Math.round(fraction * 100)));
  return `<span class="meter"><i class="${tone}" style="width:${width}%"></i></span>`;
}

/* A variant's route in the Personal lens: its plan status, and the plan and client it runs on. */
export function routeBadge(candidate, statuses = {}) {
  const route = candidate && candidate.personal;
  if (!route) return "";
  const cls = route.eligible ? "ok" : route.status === "unavailable" ? "bad" : "warn";
  const status = statuses[route.status] || route.status;
  const where = route.plan_label ? ` · ${route.plan_label}` : "";
  const why = route.reason ? ` title="${escapeHtml(route.reason)}"` : "";
  return `<span class="badge ${cls}"${why}>${escapeHtml(status + where)}${
    route.deprecated ? " · deprecated on AA" : route.paused ? " · paused" : ""
  }</span>`;
}

export function copilotBadge(copilot) {
  if (!copilot) return '<span class="badge warn">not in Copilot</span>';
  return `<span class="badge ok">Copilot · $${copilot.input_usd}/$${copilot.output_usd} per 1M</span>`;
}

/* Which role, if any, this model fills at the selected tier — the line back from a table of
   numbers to the decision the page exists to make. */
export function roleChips(current, tiers, key, effort) {
  return rolesForModel(current, key, effort)
    .map((role) => {
      const tier = (tiers || []).find((t) => t.id === role);
      return tier
        ? `<span class="tier-chip ${tier.accent}" style="margin-left:.4rem">${escapeHtml(tier.name)}</span>`
        : "";
    })
    .join("");
}

/* The notes under a table: short titled paragraphs in columns. `items` are [title, HTML]; an item
   without text is left out. */
export const notesHtml = (items) =>
  items.filter(([, html]) => html).map(([title, html]) => `<p><b>${escapeHtml(title)}</b> ${html}</p>`).join("");

/* ---------- sortable tables ----------

   Cells carry `data-sort` with the raw value, because the rendered text is formatted for
   reading — "$0.075", "59–88", "+3.8" — and sorting the formatting gives nonsense. An empty
   `data-sort` means "no value": those rows sink to the bottom in both directions. Opt-in:
   the budget breakdown carries an order that means something and is never sorted. */

const SORT_STATE = {};

function sortValue(cell) {
  const raw = cell.dataset.sort;
  if (raw === undefined) return cell.textContent.trim().toLowerCase();
  if (raw === "") return null;
  const number = Number(raw);
  return Number.isNaN(number) ? raw.toLowerCase() : number;
}

function applySort(tableId) {
  const table = document.getElementById(tableId);
  const sort = SORT_STATE[tableId];
  if (!table || !sort || !table.tBodies[0]) return;
  const body = table.tBodies[0];
  [...body.rows]
    .sort((a, b) => {
      const left = sortValue(a.cells[sort.index]);
      const right = sortValue(b.cells[sort.index]);
      if (left === null || right === null) return left === right ? 0 : left === null ? 1 : -1;
      if (left === right) return 0;
      return (left > right ? 1 : -1) * sort.dir;
    })
    .forEach((row) => body.append(row));
  [...table.tHead.rows[0].cells].forEach((th, index) => {
    if (th.dataset.nosort !== undefined) return;
    th.setAttribute("aria-sort", index === sort.index ? (sort.dir === 1 ? "ascending" : "descending") : "none");
  });
}

export function makeSortable(tableId, fallback) {
  const table = document.getElementById(tableId);
  if (!table) return;
  if (!SORT_STATE[tableId] && fallback) SORT_STATE[tableId] = fallback;
  if (!table.dataset.sortable) {
    table.dataset.sortable = "1";
    [...table.tHead.rows[0].cells].forEach((th, index) => {
      if (th.dataset.nosort !== undefined) return;
      th.tabIndex = 0;
      th.setAttribute("role", "button");
      th.setAttribute("aria-sort", "none");
      const toggle = () => {
        const current = SORT_STATE[tableId];
        // Numbers open large-first, names open A-Z: the useful end of each, first click.
        const dir = current && current.index === index ? -current.dir : th.classList.contains("num") ? -1 : 1;
        SORT_STATE[tableId] = { index, dir };
        applySort(tableId);
      };
      th.addEventListener("click", toggle);
      th.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          toggle();
        }
      });
    });
  }
  applySort(tableId);
}
