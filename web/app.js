/* Kvasir front end: /api/view supplies the board data.
   No framework, no bundler and no chart library on purpose. This file is the only entry: it
   holds the one mutable state, the actions that change it, the refresh and the render order.
   Each panel under js/ gets a read-only snapshot of that state and named callbacks; no panel
   imports this file or another panel. Native ES modules, loaded as they are — no build step. */

import { $, focusRegion, reducedMotion, scrollBehavior } from "./js/dom.js";
import { ceilingsOf } from "./js/format.js";
import { MAX_FAMILIES, candidateId, findCandidate, plan } from "./js/view.js";
import {
  CHARTS, PANELS, PANEL_STORAGE_KEY, currentPanel, readUrl, renderTabs, showPanel, storedPanel,
} from "./js/navigation.js";
import { initNews, initTheme, loadNews, store, stored } from "./js/shell.js";
import { initVerdicts, renderPatienceTabs, renderTierTabs, renderVerdicts } from "./js/verdict.js";
import { initBudget, renderBudget } from "./js/budget.js";
import {
  hideTip, initMap, renderChartDetail, renderCompare, renderFamilyPicker, renderLadder, renderMap, renderMapTabs,
  scrollToChart,
} from "./js/map.js";
import { initModels, renderModels, renderWaitFilter } from "./js/models.js";
import { renderAgents } from "./js/agents.js";
import { renderDrift, renderFreshness, renderLiveNerf, renderMethod } from "./js/sources.js";

const TIER_STORAGE_KEY = "kvasir.tier";
const PATIENCE_STORAGE_KEY = "kvasir.patience";
const MAP_STORAGE_KEY = "kvasir.map";
const url = readUrl(location.search);
const requestedKey = url.model;

const state = {
  view: null,
  showAll: false,
  tier: null,
  patience: null,
  waitFilter: null, // minutes per task, or null for any — the models table's own filter
  map: null, // which chart the map shows: cost, time, agentic or tokens
  market: false, // draw the models we cannot start behind the board, for scale
  selected: null, // the variant open in the map's detail, as key|effort
  pinned: null, // the variant pinned for comparison, as key|effort
  against: null, // the variant compared with the pinned one, as key|effort
  labels: {}, // key|effort -> label, so a variant a refresh removed can still be named
  modelNote: null, // a ?model= key the default board does not show, and why
  families: [], // model keys with their variant line drawn on the scatter, in activation order
  focusKey: false,
};

/* The read-only view of the state every panel renders from. Derived data lives here, not on
   the payload: the common speed scale of the cards, and the patience ceilings. */
function snapshot() {
  const view = state.view;
  const speeds = view.candidates.map((c) => c.speed).filter(Boolean);
  return Object.freeze({
    view,
    current: plan(view, state.tier, state.patience),
    tier: state.tier,
    patience: state.patience,
    showAll: state.showAll,
    map: state.map,
    market: state.market,
    selected: state.selected,
    pinned: state.pinned,
    against: state.against,
    families: Object.freeze([...state.families]),
    maxFamilies: MAX_FAMILIES,
    requestedKey,
    waitFilter: state.waitFilter,
    modelNote: state.modelNote,
    ceilings: ceilingsOf(view),
    scales: Object.freeze({ speed: Math.max(1, ...speeds.map((s) => s.tokens_per_second || 0)) }),
  });
}

/* A switch re-answers the whole page. The View Transition turns that into one cross-fade
   in which each card keeps its place, so the eye sees which picks moved rather than a
   flash of new text. Browsers without it, and readers who asked for less motion, get the
   plain re-render. */
function rerender() {
  if (document.startViewTransition && !reducedMotion()) {
    document.startViewTransition(() => renderAll({ animate: true }));
  } else {
    renderAll({ animate: !reducedMotion() });
  }
}

function renderMapPanel(snap = snapshot()) {
  renderMapTabs(snap);
  renderMap(snap);
  renderFamilyPicker(snap);
  renderLadder(snap);
  renderCompare(snap);
  /* The detail quotes today's role picks, so it follows the tier switch and every refresh. */
  renderChartDetail(snap);
}

function renderAll({ animate = false } = {}) {
  if (!state.view) return;
  renderTabs();
  const snap = snapshot();
  renderTierTabs(snap);
  renderPatienceTabs(snap);
  renderFreshness(snap);
  renderVerdicts(snap, animate);
  renderBudget(snap, animate);
  hideTip();
  renderMapPanel(snap);
  renderAgents(snap);
  renderDrift(snap);
  renderLiveNerf(snap);
  renderWaitFilter(snap);
  renderModels(snap);
  renderMethod(snap);
  showPanel(currentPanel() || storedPanel() || PANELS[0].id);
}

/* ---------- actions ---------- */

/* One line, outside the panels, for what changed without the reader asking: a refresh that
   removed a compared variant. Cleared by the next comparison action. */
function announce(text) {
  const box = $("#compare-status");
  if (!box) return;
  box.textContent = "";
  if (!text) return;
  const note = document.createElement("p");
  note.className = "note";
  note.textContent = text;
  box.append(note);
}

function remember(id) {
  const candidate = findCandidate(state.view, id);
  if (candidate) state.labels[id] = candidate.label;
}

function setChart(id) {
  state.map = CHARTS[id] ? id : "cost";
  store(MAP_STORAGE_KEY, state.map);
  hideTip();
}

function selectVariant(id) {
  state.selected = id;
  renderMapPanel();
}

/* After a re-render the old control is gone: focus the one that replaced it, or its region. */
function refocus(selector, fallback) {
  const target = $(selector);
  if (target) target.focus({ preventScroll: false });
  else focusRegion($(fallback));
}

function renderComparison() {
  const snap = snapshot();
  renderMapPanel(snap);
  renderModels(snap);
}

const actions = {
  setTier(id) {
    if (state.tier === id) return;
    state.tier = id;
    store(TIER_STORAGE_KEY, id);
    rerender();
  },
  setPatience(id) {
    if (state.patience === id) return;
    state.patience = id;
    store(PATIENCE_STORAGE_KEY, id);
    rerender();
  },
  /* From a verdict card: open the Map on that exact variant, keep the chosen chart, and put
     focus on the detail, which says so when this chart has no point for it. */
  jumpToMap(id) {
    if (!findCandidate(state.view, id)) return;
    showPanel("map");
    selectVariant(id);
    focusRegion($("#chart-detail"));
  },
  selectVariant,
  toggleVariant(id) {
    selectVariant(state.selected === id ? null : id);
  },
  selectFromLadder(id) {
    if (state.map !== "cost") setChart("cost");
    selectVariant(id);
    scrollToChart();
  },
  setMap(id, { focusDetail = false } = {}) {
    setChart(id);
    renderMapPanel();
    if (focusDetail) focusRegion($("#chart-detail"));
  },
  toggleFamily(key) {
    const index = state.families.indexOf(key);
    if (index !== -1) state.families.splice(index, 1);
    else if (state.families.length < MAX_FAMILIES) state.families.push(key);
    const snap = snapshot();
    renderFamilyPicker(snap);
    renderMap(snap);
  },
  toggleMarket() {
    state.market = !state.market;
    $("#toggle-market").setAttribute("aria-pressed", String(state.market));
    hideTip();
    renderMap(snapshot());
  },
  pin(id, { from = "map" } = {}) {
    if (!findCandidate(state.view, id)) return;
    announce("");
    state.pinned = id;
    state.against = null;
    remember(id);
    renderComparison();
    if (from === "models") refocus('#models button[data-pin="unpin"]', "#models");
    else refocus("#detail-pin", "#chart-detail");
  },
  unpin({ from = "map" } = {}) {
    const was = state.pinned;
    state.pinned = null;
    state.against = null;
    renderComparison();
    if (from === "models" && was) refocus(`#models button[data-pin="pin"][data-id="${CSS.escape(was)}"]`, "#models");
    else refocus("#detail-pin", "#chart-detail");
  },
  /* The second variant opens the comparison on the Map, above its own detail. */
  compareWith(id, { from = "map" } = {}) {
    if (!state.pinned || id === state.pinned || !findCandidate(state.view, id)) return;
    announce("");
    state.against = id;
    state.selected = id;
    remember(id);
    if (from === "models") showPanel("map");
    renderComparison();
    focusRegion($("#compare"));
  },
  clearCompare() {
    state.pinned = null;
    state.against = null;
    renderComparison();
    refocus("#detail-pin", "#chart-detail");
  },
  setWaitFilter(limit) {
    state.waitFilter = limit;
    const snap = snapshot();
    renderWaitFilter(snap);
    renderModels(snap);
  },
  openFullBoardForModel() {
    state.focusKey = true;
    setShowAll(true);
    load();
  },
};

/* ---------- loading ---------- */

function setShowAll(showAll) {
  state.showAll = showAll;
  $("#toggle-all").setAttribute("aria-pressed", String(showAll));
}

async function fetchView(showAll) {
  const response = await fetch(`/api/view${showAll ? "?all=1" : ""}`, { cache: "no-store" });
  return response.json();
}

/* Why a linked model is not on the default board: switched off for us, not sold by Copilot,
   sold but never scored at a named effort, or a key nobody here knows. */
function absentModel(view, key) {
  const excluded = (view.excluded || []).find((c) => c.key === key);
  const market = (view.market || []).find((m) => m.key === key);
  const sold = (view.copilot_only || []).find((m) => m.key === key);
  if (excluded) return { key, label: excluded.label.split(" · ")[0], reason: excluded.unavailable_reason, open: true };
  if (market) return { key, label: market.label.split(" · ")[0], reason: market.reason, open: true };
  if (sold) return { key, label: sold.label, reason: "sold by Copilot but not scored at a named effort", open: true };
  return { key, label: null, reason: null, open: false };
}

/* A refresh that no longer carries a compared variant ends the comparison and says so. The
   same model at another effort is never put in its place. */
function dropLostComparison(view) {
  const lost = [state.pinned, state.against].filter((id) => id && !findCandidate(view, id));
  if (!lost.length) return;
  const names = lost.map((id) => state.labels[id] || id.replace("|", " · "));
  state.pinned = null;
  state.against = null;
  announce(
    `${names.join(" and ")} ${lost.length > 1 ? "are" : "is"} no longer on the board after the data refresh, ` +
      "so the comparison was cleared. No other effort was put in its place."
  );
}

let viewRequest = 0;

async function load({ animate = false, initial = false } = {}) {
  const request = ++viewRequest;
  const view = await fetchView(state.showAll);
  if (request !== viewRequest) return;

  // A link from Edda (?model=<key>) selects that model. The default verdict stays as it is:
  // a key the default board does not show gets a note and an explicit button, never a silent
  // switch to the full board, which would re-plan all nine plans with models we cannot run.
  if ((initial || state.focusKey) && requestedKey) {
    const variants = view.candidates.filter((c) => c.key === requestedKey);
    // The API lists candidates in descending score order.
    const pick = variants.find((c) => c.priced) || variants[0];
    if (pick) {
      state.selected = candidateId(pick);
      state.families = [requestedKey, ...state.families.filter((key) => key !== requestedKey)].slice(0, MAX_FAMILIES);
      state.modelNote = null;
    } else if (initial) {
      state.modelNote = absentModel(view, requestedKey);
    }
    state.focusKey = false;
  }
  dropLostComparison(view);
  state.view = view;

  const plans = view.plans || {};
  if (!plans[state.tier]) {
    const remembered = stored(TIER_STORAGE_KEY);
    state.tier = remembered && plans[remembered] ? remembered : view.default_tier;
  }
  if (!CHARTS[state.map]) {
    // A link can name the chart (?map=time), so a colleague lands on the one being discussed.
    const remembered = stored(MAP_STORAGE_KEY);
    state.map = url.map || (CHARTS[remembered] ? remembered : "cost");
    if (url.market) {
      state.market = true;
      $("#toggle-market").setAttribute("aria-pressed", "true");
    }
  }
  const levels = (view.patience || []).map((p) => p.id);
  if (!levels.includes(state.patience)) {
    const remembered = stored(PATIENCE_STORAGE_KEY);
    state.patience = levels.includes(remembered) ? remembered : view.default_patience;
  }

  renderAll({ animate: animate && !reducedMotion() });
  if (initial && requestedKey && currentPanel() === "models") {
    $("#models tbody .row-focus")?.scrollIntoView({ block: "center", inline: "nearest" });
  }
}

/* ---------- boot ---------- */

$("#toggle-all").addEventListener("click", () => {
  setShowAll(!state.showAll);
  load();
});

initTheme();
initVerdicts(actions);
initBudget();
initMap(actions);
initModels(actions);
initNews({
  returningKeys: [TIER_STORAGE_KEY, PATIENCE_STORAGE_KEY, PANEL_STORAGE_KEY, MAP_STORAGE_KEY],
  onGo({ panel, map }) {
    if (map) {
      setChart(map);
      if (state.view) renderMapPanel();
    }
    showPanel(panel, { scroll: true });
    $("#section-tabs").scrollIntoView({ behavior: scrollBehavior(), block: "start" });
  },
});

// The one orchestrated moment is the first paint: the three waits run against each other.
// The five-minute refresh redraws quietly.
load({ animate: true, initial: true }).then(loadNews);
setInterval(load, 5 * 60 * 1000);
