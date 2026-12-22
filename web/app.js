/* Kvasir front end: /api/view supplies the board data.
   No framework, no bundler and no chart library on purpose. This file is the only entry: it
   holds the one mutable state, the actions that change it, the refresh and the render order.
   Each panel under js/ gets a read-only snapshot of that state and named callbacks; no panel
   imports this file or another panel. Native ES modules, loaded as they are — no build step. */

import { $, focusRegion, keepFocus, reducedMotion, scrollBehavior } from "./js/dom.js";
import { ceilingsOf } from "./js/format.js";
import { MAX_FAMILIES, candidateId, findCandidate, plan } from "./js/view.js";
import {
  CHARTS, LENSES, PANELS, PANEL_STORAGE_KEY, currentPanel, readUrl, relabelTabs, renderTabs, shareSearch, showPanel,
  storedPanel,
} from "./js/navigation.js";
import { initGloss, initNews, initTheme, loadNews, store, stored } from "./js/shell.js";
import { initVerdicts, renderLensTabs, renderPatienceTabs, renderTierTabs, renderVerdicts } from "./js/verdict.js";
import { initBudget, renderBudget } from "./js/budget.js";
import {
  hideTip, initMap, renderChartDetail, renderCompare, renderFamilyPicker, renderLadder, renderMap, renderMapTabs,
  revealDetail, scrollToChart,
} from "./js/map.js";
import { initModels, renderModels, renderWaitFilter } from "./js/models.js";
import { renderAgents } from "./js/agents.js";
import { renderDrift, renderFreshness, renderLiveNerf, renderMethod } from "./js/sources.js";

const TIER_STORAGE_KEY = "kvasir.tier";
const PATIENCE_STORAGE_KEY = "kvasir.patience";
const MAP_STORAGE_KEY = "kvasir.map";
// The Personal plans the reader left out, as a comma list. Remembered in this browser only:
// a shared link never carries it, so a colleague opens all three plans.
const PAUSED_STORAGE_KEY = "kvasir.paused";
// The plan ids the API accepts in pause= (kvasir/personal.py PLAN_IDS). A stored id outside
// this list is dropped, never sent: the API answers 400 to an unknown plan.
const PLAN_IDS = ["chatgpt-plus", "claude-pro", "google-ai-pro"];
const url = readUrl(location.search);
const requestedKey = url.model;

const state = {
  view: null,
  // The audience: "organisation" (always the landing view on "/") or "personal". Committed only
  // together with the answer that belongs to it, so a slow response can never relabel one
  // audience's picks as the other's.
  lens: "organisation",
  paused: new Set(), // Personal plans the reader left out; remembered in this browser, never shared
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
    lens: state.lens,
    paused: Object.freeze([...state.paused]),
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
  keepFocus(() => drawMapPanel(snap));
}

function drawMapPanel(snap) {
  renderMapTabs(snap);
  renderMap(snap);
  renderFamilyPicker(snap);
  renderLadder(snap);
  renderCompare(snap);
  /* The detail quotes today's role picks, so it follows the tier switch and every refresh. */
  renderChartDetail(snap);
}

function renderAll(options) {
  if (state.view) keepFocus(() => drawAll(options));
}

function drawAll({ animate = false } = {}) {
  renderTabs();
  relabelTabs(state.lens);
  const snap = snapshot();
  renderLensTabs(snap);
  renderTierTabs(snap);
  renderPatienceTabs(snap);
  renderFreshness(snap);
  renderVerdicts(snap, animate);
  renderBudget(snap, animate);
  hideTip();
  drawMapPanel(snap);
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
  if (id) window.bnMeasure?.("model_selected");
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

/* The address follows the audience, patience and full board, so a link reproduces the view —
   except a paused plan: it stays in this browser, and a shared link restores all three. */
function syncUrl() {
  const search = shareSearch({
    lens: state.lens,
    patience: state.patience,
    showAll: state.showAll,
    model: requestedKey,
    map: url.map,
    market: url.market,
  });
  if (search !== location.search) history.replaceState(null, "", `${location.pathname}${search}${location.hash}`);
}

function storedPaused() {
  const ids = (stored(PAUSED_STORAGE_KEY) || "").split(",");
  return new Set(PLAN_IDS.filter((id) => ids.includes(id)));
}

// The selection asked for but not answered yet, so two quick toggles both count.
let requestedPaused = null;

const actions = {
  setLens(id) {
    if (!LENSES.includes(id) || id === state.lens) return;
    // The full board is a hypothetical of one audience; it never carries over to the other.
    setShowAll(false);
    window.bnMeasure?.("audience_changed");
    load({ lens: id, animate: true, paused: id === "personal" ? storedPaused() : new Set() });
  },
  /* From the deck switch or a Subscriptions card. Only the card asks for focus back: the
     deck switch keeps its own focus when it is redrawn. */
  togglePause(id, { from = "card" } = {}) {
    if (state.lens !== "personal" || !PLAN_IDS.includes(id)) return;
    const paused = new Set(requestedPaused || state.paused);
    if (paused.has(id)) paused.delete(id);
    else paused.add(id);
    requestedPaused = paused;
    store(PAUSED_STORAGE_KEY, [...paused].sort().join(","));
    load({ paused, animate: true, refocusPause: from === "card" ? id : null });
  },
  setTier(id) {
    if (state.tier === id) return;
    window.bnMeasure?.("budget_changed");
    state.tier = id;
    store(TIER_STORAGE_KEY, id);
    rerender();
  },
  setPatience(id) {
    if (state.patience === id) return;
    window.bnMeasure?.("patience_changed");
    state.patience = id;
    store(PATIENCE_STORAGE_KEY, id);
    syncUrl();
    rerender();
  },
  /* From a verdict card: open the Map on that exact variant, keep the chosen chart, and put
     focus on the detail, which says so when this chart has no point for it. */
  jumpToMap(id) {
    if (!findCandidate(state.view, id)) return;
    window.bnMeasure?.("recommendation_opened");
    showPanel("map");
    selectVariant(id);
    focusRegion($("#chart-detail"), { scroll: false });
    revealDetail({ fromChart: true });
  },
  selectVariant,
  toggleVariant(id) {
    selectVariant(state.selected === id ? null : id);
    revealDetail();
  },
  selectFromLadder(id) {
    if (state.map !== "cost") setChart("cost");
    selectVariant(id);
    scrollToChart();
  },
  setMap(id, { focusDetail = false } = {}) {
    window.bnMeasure?.("chart_changed");
    setChart(id);
    renderMapPanel();
    if (focusDetail) focusRegion($("#chart-detail"));
  },
  toggleFamily(key) {
    const index = state.families.indexOf(key);
    if (index !== -1) state.families.splice(index, 1);
    else if (state.families.length < MAX_FAMILIES) state.families.push(key);
    const snap = snapshot();
    keepFocus(() => {
      renderFamilyPicker(snap);
      renderMap(snap);
    });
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
    window.bnMeasure?.("comparison_opened");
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

async function fetchView(lens, showAll, paused) {
  const params = new URLSearchParams();
  if (lens === "personal") {
    params.set("lens", "personal");
    if (paused.size) params.set("pause", [...paused].sort().join(","));
  }
  if (showAll) params.set("all", "1");
  const query = params.toString();
  const response = await fetch(`/api/view${query ? `?${query}` : ""}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

/* Why a linked model is not on the default board: switched off for us, not sold by Copilot,
   sold but never scored at a named effort, or a key nobody here knows. */
function absentModel(view, key) {
  const excluded = (view.excluded || []).find((c) => c.key === key);
  const market = (view.market || []).find((m) => m.key === key);
  const sold = (view.copilot_only || []).find((m) => m.key === key);
  // In Organisation, a model a Personal plan includes gets a deliberate link to that lens.
  const personal = view.lens !== "personal" && (view.personal_keys || []).includes(key);
  if (excluded) {
    return { key, label: excluded.label.split(" · ")[0], reason: excluded.unavailable_reason, open: true, personal };
  }
  if (market) return { key, label: market.label.split(" · ")[0], reason: market.reason, open: true, personal };
  if (sold) return { key, label: sold.label, reason: "sold by Copilot but not scored at a named effort", open: true, personal };
  return { key, label: null, reason: null, open: false, personal };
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

/* What the page draws from, without the fields that move on every poll. The sources and the
   plans' evidence print their age, so those two are redrawn even when nothing else moved. */
function boardOf(view) {
  const { generated_at, drift_age_hours, sources, archive, subscriptions, ...board } = view;
  return JSON.stringify(board);
}

let viewRequest = 0;

async function load({
  animate = false,
  initial = false,
  lens = state.lens,
  paused = requestedPaused || state.paused,
  refocusPause = null,
  background = false,
} = {}) {
  const request = ++viewRequest;
  const switching = lens !== state.lens;
  let view;
  try {
    view = await fetchView(lens, state.showAll, paused);
  } catch {
    // Keep the previous, labelled view, and put the switches back to what it answers.
    if (request === viewRequest) {
      requestedPaused = null;
      if (state.view) renderAll();
      else {
        $("#verdict-sub").textContent = "The board could not be read. This page tries again every 5 minutes.";
        loaded();
      }
    }
    return;
  }
  // A late answer, or an answer for another audience, is dropped: it must never relabel the
  // picks on screen.
  if (request !== viewRequest || (view.lens || "organisation") !== lens) return;
  requestedPaused = null;
  state.lens = lens;
  state.paused = new Set(lens === "personal" ? paused : []);
  if (switching) {
    state.pinned = null;
    state.against = null;
    state.modelNote = null;
  }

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
  const quiet = background && state.view && boardOf(view) === boardOf(state.view);
  state.view = view;
  if (quiet) {
    // Nothing on the board moved: leave the chart, the tooltip and the focus alone.
    const snap = snapshot();
    keepFocus(() => {
      renderFreshness(snap);
      renderBudget(snap, false);
    });
    return;
  }

  const plans = view.plans || {};
  if (view.lens !== "personal" && !plans[state.tier]) {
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
    state.patience = levels.includes(url.patience)
      ? url.patience
      : levels.includes(remembered)
      ? remembered
      : view.default_patience;
  }
  syncUrl();

  renderAll({ animate: animate && !reducedMotion() });
  loaded();
  if (refocusPause) $(`#subscriptions [data-pause="${CSS.escape(refocusPause)}"]`)?.focus();
  if (initial && requestedKey && currentPanel() === "models") {
    $("#models tbody .row-focus")?.scrollIntoView({ block: "center", inline: "nearest" });
  }
}

/* Until the first answer the page below the switches is not painted (see data-loading in the
   stylesheet), so the board arrives in place instead of pushing the sections down. */
function loaded() {
  delete document.documentElement.dataset.loading;
}

/* ---------- boot ---------- */

$("#toggle-all").addEventListener("click", () => {
  setShowAll(!state.showAll);
  load();
});

// The address may ask for Personal, a patience and the full board. A saved choice never does:
// "/" always opens on Organisation.
state.lens = url.lens;
if (state.lens === "personal") state.paused = storedPaused();
if (url.all) setShowAll(true);

initTheme();
initGloss();
initVerdicts(actions);
initBudget(actions);
initMap(actions);
initModels(actions);
initNews({
  returningKeys: [TIER_STORAGE_KEY, PATIENCE_STORAGE_KEY, PANEL_STORAGE_KEY, MAP_STORAGE_KEY, PAUSED_STORAGE_KEY],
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
setInterval(() => load({ background: true }), 5 * 60 * 1000);
