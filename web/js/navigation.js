/* Where the reader is: the five panels, the legacy ids that still open them, the tab strip's
   keyboard behaviour, the one-of-several radio groups, and what the address says.

   The page grew past the point where scrolling is navigation. The verdict stays pinned above —
   it is the reason the page exists — and everything below it is one switchable panel.
   The map comes first: intelligence against cost and against time is the page's main source
   of knowledge, and the tab most visitors should land on. */

export const PANEL_STORAGE_KEY = "kvasir.panel";

export const PANELS = [
  { id: "map", label: "Map" },
  { id: "budget", label: "Budget" },
  { id: "agents", label: "Coding agents" },
  { id: "models", label: "All models" },
  { id: "method", label: "Method" },
];
/* Panel ids from before v2.23, in old links, saved tabs and changelog entries: each opens the
   panel that holds it now, and unfolds or scrolls to the part it was. */
export const LEGACY_PANELS = {
  value: { panel: "map", reveal: "#ladder-fold", label: "Value ladder" },
  drift: { panel: "method", reveal: "#archived-drift", label: "Archived drift" },
};
/* The map's charts, by the id a link (?map=) and a changelog entry use. */
export const CHARTS = {
  cost: "Cost per task",
  time: "Time per task",
  agentic: "Agentic",
  tokens: "Output tokens per task",
};

export const knownPanel = (id) => PANELS.some((panel) => panel.id === id) || Object.hasOwn(LEGACY_PANELS, id);

/* The panel an id opens, and the legacy part to reveal in it. Unknown ids open the first. */
export function resolvePanel(id) {
  const legacy = Object.hasOwn(LEGACY_PANELS, id) ? LEGACY_PANELS[id] : null;
  if (legacy) return { panel: legacy.panel, legacy };
  return { panel: PANELS.some((panel) => panel.id === id) ? id : PANELS[0].id, legacy: null };
}

/* The two audiences. Organisation is the landing view on "/" and is never replaced by a saved
   choice: Personal opens only from the radio or from an address that says lens=personal. */
export const LENSES = ["organisation", "personal"];
export const PATIENCE_IDS = ["fast", "balanced", "any"];
/* The panel's visible name per audience; its id never changes. */
export const PANEL_LABELS = { personal: { budget: "Subscriptions" } };

export function panelLabel(id, lens) {
  const panel = PANELS.find((p) => p.id === id);
  return (PANEL_LABELS[lens] && PANEL_LABELS[lens][id]) || (panel ? panel.label : id);
}

/* What the address asks for: a model (from Edda), a chart, the market overlay, the audience,
   the patience and the full board. Unknown values are ignored, never guessed. */
export function readUrl(search) {
  const params = new URLSearchParams(search);
  const map = params.get("map");
  const patience = params.get("patience");
  return {
    model: params.get("model"),
    map: Object.hasOwn(CHARTS, map || "") ? map : null,
    market: params.get("market") === "1",
    lens: params.get("lens") === "personal" ? "personal" : "organisation",
    patience: PATIENCE_IDS.includes(patience) ? patience : null,
    all: params.get("all") === "1",
  };
}

/* The address for the current view, to share. Paused plans are never in it: a shared link
   restores all three plans. Organisation keeps its old addresses: no lens, no patience. */
export function shareSearch({ lens, patience, showAll, model, map, market }) {
  const params = new URLSearchParams();
  if (lens === "personal") {
    params.set("lens", "personal");
    if (PATIENCE_IDS.includes(patience)) params.set("patience", patience);
  }
  if (showAll) params.set("all", "1");
  if (model) params.set("model", model);
  if (map) params.set("map", map);
  if (market) params.set("market", "1");
  const text = params.toString();
  return text ? `?${text}` : "";
}

/* A changelog entry's "show me" label: the panel, and the chart or the legacy part. */
export function whereLabel(where) {
  const legacy = Object.hasOwn(LEGACY_PANELS, where.panel) ? LEGACY_PANELS[where.panel] : null;
  const panel = PANELS.find((p) => p.id === (legacy ? legacy.panel : where.panel));
  const chart = where.panel === "map" && where.map && CHARTS[where.map] ? ` — ${CHARTS[where.map]}` : "";
  return panel ? `Open ${panel.label}${legacy ? ` — ${legacy.label}` : chart}` : "";
}

/* ---------- in the browser ---------- */

let openPanel = null;
export const currentPanel = () => openPanel;

const motion = () => (window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth");

export function storedPanel() {
  const fromHash = (location.hash || "").replace("#", "");
  if (knownPanel(fromHash)) return fromHash;
  try {
    return localStorage.getItem(PANEL_STORAGE_KEY);
  } catch {
    return null;
  }
}

/* A legacy id opens its new home, then unfolds the disclosure or scrolls to the heading. */
function revealLegacy(legacy) {
  const target = document.querySelector(legacy.reveal);
  if (!target) return;
  if (target.tagName === "DETAILS") target.open = true;
  requestAnimationFrame(() => target.scrollIntoView({ behavior: motion(), block: "start" }));
}

export function showPanel(id, { scroll = false } = {}) {
  const { panel: known, legacy } = resolvePanel(id);
  openPanel = known;
  try {
    localStorage.setItem(PANEL_STORAGE_KEY, known);
  } catch {
    /* private browsing: the switch works, it just forgets */
  }
  if (location.hash !== `#${known}`) history.replaceState(null, "", `#${known}`);

  // Scoped to sections on purpose: the tab buttons carry the same attribute.
  // "until-found" keeps a hidden panel searchable: find-in-page for a model name opens the tab
  // it is on (beforematch, below). Where it is unsupported it is plain hidden.
  document.querySelectorAll("section[data-panel]").forEach((section) => {
    section.hidden = section.dataset.panel === known ? false : "until-found";
  });
  document.querySelectorAll("#section-tabs .tab").forEach((tab) => {
    const selected = tab.dataset.panel === known;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    // On a phone the strip scrolls sideways: bring the open tab into it, without moving the page.
    const strip = tab.parentElement;
    if (selected && strip.scrollWidth > strip.clientWidth) {
      strip.scrollTo({ left: tab.offsetLeft - (strip.clientWidth - tab.offsetWidth) / 2 });
    }
  });

  // Only pull the page up when the new panel starts above the tab strip: switching while the
  // verdict is on screen should not move anything. The strip is sticky, so its own position never
  // says how far down the reader was; the panel's does. No smooth scroll: the content is new.
  const tabs = document.querySelector("#section-tabs");
  const section = document.querySelector(`section[data-panel="${known}"]`);
  if (scroll && tabs && section) {
    const hidden = section.getBoundingClientRect().top - tabs.getBoundingClientRect().bottom;
    if (hidden < 0) window.scrollBy({ top: hidden - 16, behavior: "instant" });
  }
  if (legacy) revealLegacy(legacy);
  return known;
}

/* The tab names for one audience: Budget reads "Subscriptions" in Personal. */
export function relabelTabs(lens) {
  document.querySelectorAll("#section-tabs .tab").forEach((tab) => {
    tab.textContent = panelLabel(tab.dataset.panel, lens);
  });
}

export function renderTabs() {
  const box = document.querySelector("#section-tabs");
  if (!box || box.dataset.ready) return;
  box.dataset.ready = "1";
  PANELS.forEach((panel) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.className = "tab";
    tab.setAttribute("role", "tab");
    tab.id = `tab-${panel.id}`;
    tab.dataset.panel = panel.id;
    tab.setAttribute("aria-selected", "false");
    tab.tabIndex = -1;
    tab.textContent = panel.label;
    box.append(tab);
  });
  box.addEventListener("click", (event) => {
    const tab = event.target.closest(".tab");
    if (tab) showPanel(tab.dataset.panel, { scroll: true });
  });
  document.querySelectorAll("section[data-panel]").forEach((section) => {
    section.setAttribute("role", "tabpanel");
    section.setAttribute("aria-labelledby", `tab-${section.dataset.panel}`);
    section.addEventListener("beforematch", () => showPanel(section.dataset.panel));
  });
  // One tab stop for the strip; the arrows move between tabs and Enter or Space opens one.
  // Opening is not on focus because a panel swap moves the page and rewrites the address.
  box.addEventListener("keydown", (event) => {
    const tabs = [...box.querySelectorAll(".tab")];
    const at = tabs.indexOf(document.activeElement);
    if (at < 0) return;
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    tabs[(to + tabs.length) % tabs.length].focus();
  });
}

/* ---------- one-of-several switches ----------
   Tier, patience and chart each pick one option from a few, which is what a radio group is —
   not tabs: there is no panel per option. Native radios give the arrow keys, the single tab
   stop and the screen-reader announcement for free; the label carries the look the buttons
   had. A switch re-renders the page, so focus is put back on the checked option. */
export function radioGroup(box, name, options, pick) {
  const hadFocus = box.contains(document.activeElement);
  box.innerHTML = "";
  options.forEach((option) => {
    const wrapper = document.createElement("template");
    wrapper.innerHTML = `<label class="${option.cls}">
      <input type="radio" name="${name}" ${option.checked ? "checked" : ""}>
      ${option.html}
    </label>`.trim();
    const label = wrapper.content.firstElementChild;
    const input = label.querySelector("input");
    input.value = option.value;
    input.addEventListener("change", () => pick(option.value));
    box.append(label);
  });
  if (hadFocus) {
    const checked = box.querySelector("input:checked");
    if (checked) checked.focus({ preventScroll: true });
  }
}
