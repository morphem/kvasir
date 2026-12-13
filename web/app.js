/* Kvasir front end: /api/view supplies the board data.
   No framework and no chart library on purpose — the whole page is one file the browser
   parses in a blink, and the SVG here is simpler than the config a chart library would need. */

const TIER_STORAGE_KEY = "kvasir.tier";
const PATIENCE_STORAGE_KEY = "kvasir.patience";
const PANEL_STORAGE_KEY = "kvasir.panel";
const requestedKey = new URLSearchParams(location.search).get("model");

/* The page grew past the point where scrolling is navigation: seven sections of tables, and
   the one you want is always the fourth or the fifth. The verdict stays pinned above — it is
   the reason the page exists — and everything below it becomes one switchable panel, so a
   question like "what do all the Opus variants wait" is a click rather than a hunt. */
/* The map comes first: intelligence against cost and against time is the page's main source
   of knowledge, and the tab most visitors should land on. Five panels since v2.23: the value
   ladder folds out under the cost chart, and the archived drift table lives in Method. */
const PANELS = [
  { id: "map", label: "Map" },
  { id: "budget", label: "Budget" },
  { id: "agents", label: "Coding agents" },
  { id: "models", label: "All models" },
  { id: "method", label: "Method" },
];
/* Panel ids from before v2.23, in old links, saved tabs and changelog entries: each opens the
   panel that holds it now, and unfolds or scrolls to the part it was. */
const LEGACY_PANELS = {
  value: { panel: "map", reveal: "#ladder-fold", label: "Value ladder" },
  drift: { panel: "method", reveal: "#archived-drift", label: "Archived drift" },
};
const state = {
  view: null,
  showAll: false,
  tier: null,
  patience: null,
  waitFilter: null, // minutes per task, or null for any — the models table's own filter
  map: null, // which chart the map shows: cost, time or tokens
  market: false, // draw the models we cannot start behind the board, for scale
  selected: null,
  modelNote: null, // a ?model= key the default board does not show, and why
  verdictLog: null, // /api/recommendations, read when the Budget fold-out opens
  families: [], // model keys with their variant line drawn on the scatter, in activation order
};

/* Family line colours, in activation order. The frontier stays dashed grey-cyan, so even
   the first hue reads as a different kind of line; three is where distinct hues run out. */
// Colours are the stylesheet's tokens, never hex here: the page has a light and a dark face,
// and a literal would stay dark on white. SVG takes them through style="", because a CSS
// variable is not allowed in a presentation attribute.
const FAMILY_HUES = ["var(--cyan)", "var(--violet)", "var(--amber)"];
const MAX_FAMILIES = FAMILY_HUES.length;

function familyHue(key) {
  const index = state.families.indexOf(key);
  return index === -1 ? null : FAMILY_HUES[index];
}

/* The tier and the patience are view settings, not a user account: they live in
   localStorage, survive every reload and deploy, and fall back to what the server nominates. */
function stored(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function store(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* private browsing: the switch still works, it just forgets between visits */
  }
}

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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

const knownPanel = (id) => PANELS.some((panel) => panel.id === id) || id in LEGACY_PANELS;

function storedPanel() {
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
  const target = $(legacy.reveal);
  if (!target) return;
  if (target.tagName === "DETAILS") target.open = true;
  requestAnimationFrame(() =>
    target.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" })
  );
}

function showPanel(id, { scroll = false } = {}) {
  const legacy = Object.hasOwn(LEGACY_PANELS, id) ? LEGACY_PANELS[id] : null;
  if (legacy) {
    showPanel(legacy.panel);
    revealLegacy(legacy);
    return;
  }
  const known = PANELS.some((panel) => panel.id === id) ? id : PANELS[0].id;
  state.panel = known;
  try {
    localStorage.setItem(PANEL_STORAGE_KEY, known);
  } catch {
    /* private browsing: the switch works, it just forgets */
  }
  if (location.hash !== `#${known}`) history.replaceState(null, "", `#${known}`);

  // Scoped to sections on purpose: the tab buttons carry the same attribute, and an
  // unscoped query hid six of the seven switches it had just drawn.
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

  // Only pull the page up when the tab strip has scrolled out of sight — switching while
  // the verdict is on screen should not move anything.
  const tabs = $("#section-tabs");
  if (scroll && tabs && tabs.getBoundingClientRect().top < 0) {
    tabs.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
  }
}

function renderTabs() {
  const box = $("#section-tabs");
  if (!box || box.dataset.ready) return;
  box.dataset.ready = "1";
  PANELS.forEach((panel) => {
    const tab = tag(
      `<button type="button" class="tab" role="tab" id="tab-${panel.id}" data-panel="${panel.id}"
        aria-selected="false" tabindex="-1">${escapeHtml(panel.label)}</button>`
    );
    tab.addEventListener("click", () => showPanel(panel.id, { scroll: true }));
    box.append(tab);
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

function plan(tier = state.tier) {
  const plans = (state.view && state.view.plans) || {};
  const byPatience = plans[tier] || Object.values(plans)[0] || {};
  return byPatience[state.patience] || Object.values(byPatience)[0] || null;
}

/* ---------- variant selection: the chart and the ladder share one detail panel ---------- */

const candidateId = (c) => `${c.key}|${c.effort}`;

function findCandidate(id) {
  if (!state.view || !id) return null;
  return state.view.candidates.find((c) => candidateId(c) === id) || null;
}

function frontierIds() {
  return new Set((state.view ? state.view.ladder : []).map((rung) => `${rung.key}|${rung.effort}`));
}

/* The frontier rung that already beats this variant: the first one, walking up from the
   cheapest, whose score reaches it. A variant off the frontier is exactly a variant such a
   rung exists for — that is what "dominated" means here. */
function dominatorOf(candidate) {
  return (state.view ? state.view.ladder : []).find((rung) => rung.score >= candidate.score) || null;
}

function selectVariant(id) {
  state.selected = id;
  renderMap(state.view);
  renderChartDetail();
  renderLadder(state.view);
}

function toggleVariant(id) {
  selectVariant(state.selected === id ? null : id);
}

/* ---------- family lines: one model's effort ladder drawn through its dots ---------- */

function familyName(candidates) {
  return candidates[0].label.split(" · ")[0];
}

/* Every current model, as a chip that colours its dots. With two or more efforts it also draws
   a line, low to max, so on every chart it reads as the same thing — what turning the effort
   dial up buys, and what it costs. A model the source ran at one effort only (Gemini 4 Argon)
   still gets its chip: leaving it out made it impossible to find on the chart.
   Alphabetical, so the list never reshuffles when scores move. */
function families(view) {
  const groups = new Map();
  // Show current models and the model named in the link.
  view.candidates.filter((c) => !c.deprecated || c.key === requestedKey).forEach((c) => {
    if (!groups.has(c.key)) groups.set(c.key, []);
    groups.get(c.key).push(c);
  });
  return [...groups.values()]
    .map((members) => ({
      key: members[0].key,
      name: familyName(members),
      variants: members.sort((a, b) => (EFFORT_RANK[a.effort] ?? 9) - (EFFORT_RANK[b.effort] ?? 9)),
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function toggleFamily(key) {
  const index = state.families.indexOf(key);
  if (index !== -1) {
    state.families.splice(index, 1);
  } else if (state.families.length < MAX_FAMILIES) {
    state.families.push(key);
  }
  renderFamilyPicker(state.view);
  renderMap(state.view);
}

function renderFamilyPicker(view) {
  const box = $("#family-picker");
  if (!box || !view) return;
  const all = families(view);
  if (!all.length) {
    box.innerHTML = "";
    box.hidden = true;
    return;
  }
  const full = state.families.length >= MAX_FAMILIES;
  box.innerHTML =
    `<span class="eyebrow" style="align-self:center">Variant lines</span>` +
    all
      .map((family) => {
        const active = state.families.includes(family.key);
        const blocked = !active && full;
        const hue = familyHue(family.key);
        return `<button class="family-chip" data-key="${escapeHtml(family.key)}"
            aria-pressed="${active}" ${blocked ? "disabled" : ""}
            ${active && hue ? `style="border-color:${hue};color:${hue}"` : ""}>
          <i style="background:${hue || "var(--dot)"}"></i>${escapeHtml(family.name)}
          <b class="dim" style="font-weight:400">${family.variants.length}</b>
        </button>`;
      })
      .join("");
  box.hidden = false;
  box.querySelectorAll(".family-chip:not([disabled])").forEach((chip) => {
    chip.addEventListener("click", () => toggleFamily(chip.getAttribute("data-key")));
  });
}

const $ = (sel) => document.querySelector(sel);
const usd = (value) =>
  value === null || value === undefined ? "—" : `$${value < 1 ? value.toFixed(2) : value.toFixed(2)}`;
/* The Intelligence Index is a score, not a percentage: it is printed bare. */
const idx = (value) => (value === null || value === undefined ? "—" : value.toFixed(1));
const secs = (value) =>
  value === null || value === undefined ? "—" : value < 10 ? `${value.toFixed(1)} s` : `${Math.round(value)} s`;
const taskCredits = (candidate, view) =>
  candidate && candidate.cost_usd !== null && candidate.cost_usd !== undefined
    ? candidate.cost_usd / ((view && view.credit_usd) || 0.01)
    : null;
const num = (value) => (value === null || value === undefined ? "—" : value.toLocaleString("en-US"));
const credits = (value) =>
  value === null || value === undefined ? "—" : Math.round(value).toLocaleString("en-US");

function ago(iso) {
  if (!iso) return "no data";
  const then = new Date(iso);
  const minutes = Math.round((Date.now() - then.getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  return days === 1 ? "yesterday" : `${days} days ago`;
}

function until(iso) {
  if (!iso) return null;
  const minutes = Math.round((new Date(iso).getTime() - Date.now()) / 60000);
  if (minutes <= 0) return "due now";
  if (minutes < 60) return `next in ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `next in ${hours} h ${rest} min` : `next in ${hours} h`;
}

/* AI Stupid Level is retired (its data API became paid-only on 2026-11-26). Its last reading
   stays on the page, always with its date, and never reads as current. */
function driftArchive() {
  const source = state.view && state.view.sources && state.view.sources.stupidlevel;
  return source && source.retired ? source : null;
}

const dayMonth = (iso) =>
  iso ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }) : "?";

function tag(html) {
  const wrapper = document.createElement("template");
  wrapper.innerHTML = html.trim();
  return wrapper.content.firstElementChild;
}

const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );

function eddaCard(key) {
  return (state.view && state.view.edda_cards && state.view.edda_cards[key]) || null;
}

function eddaLink(key, label = "Model card") {
  const card = eddaCard(key);
  if (!card) return "";
  return `<a class="edda-link" href="${escapeHtml(card.url)}" target="_blank" rel="noopener"
    aria-label="${escapeHtml(`${label} for ${card.name}`)}">${label} ↗</a>`;
}

/* ---------- freshness strip ----------
   Verdict first: on a phone five chips used to push the first pick below the fold. Only what
   needs attention stays above the verdict — a failing or overdue source, an archived one, an
   assumed credit rate. Every source, with its link, age and next poll, is in the disclosure
   under the cards, and its summary says how many are current. */

function sourceState(source) {
  if (source.retired) return "retired";
  if (source.last_error) return "bad";
  const overdue =
    source.last_run &&
    (Date.now() - new Date(source.last_run).getTime()) / 60000 > source.interval_minutes * 2.5;
  if (overdue || !source.captured_at) return "stale";
  return "ok";
}

function sourceChip(source, { full = false } = {}) {
  const status = sourceState(source);
  if (status === "retired") {
    // Not polled, so it is neither due nor failing: an archive, and the chip says so in words.
    return tag(`<a class="chip" href="${escapeHtml(source.url)}" target="_blank" rel="noopener"
           title="${escapeHtml(source.label)} — retired: stopped on ${escapeHtml(source.retired_on)}, when ${escapeHtml(source.retired_reason)}. Last reading ${escapeHtml((source.captured_at || "").slice(0, 16).replace("T", " "))} UTC.">
           <i class="dot retired"></i>${escapeHtml(source.label)}
           <b class="dim" style="font-weight:400">archived · last read ${escapeHtml(dayMonth(source.captured_at))}</b>
         </a>`);
  }
  const every =
    source.interval_minutes >= 60
      ? `every ${Math.round(source.interval_minutes / 60)} h`
      : `every ${source.interval_minutes} min`;
  const due = until(source.next_run) || every;
  const dot = status === "bad" ? "bad" : status === "stale" ? "stale" : "";
  const word = status === "bad" ? "failing · " : status === "stale" && source.captured_at ? "stale · " : "";
  return tag(`<a class="chip" href="${escapeHtml(source.url)}" target="_blank" rel="noopener"
         title="${escapeHtml(source.label)} — last change ${escapeHtml(ago(source.captured_at))}, ${escapeHtml(due)}, polled ${every}">
         <i class="dot ${dot}"></i>${escapeHtml(source.label)}
         <b class="dim" style="font-weight:400">${escapeHtml(
           word + (source.captured_at ? ago(source.captured_at) : "not read yet")
         )}${
           full ? ` · ${escapeHtml(due)}` : ""
         }</b>
       </a>`);
}

function renderFreshness(view) {
  const sources = view.sources || {};
  const alerts = $("#freshness");
  const all = $("#freshness-all");
  alerts.innerHTML = "";
  all.innerHTML = "";
  const counts = { ok: 0, bad: 0, stale: 0, retired: 0 };
  Object.values(sources).forEach((source) => {
    const status = sourceState(source);
    counts[status] += 1;
    if (status !== "ok") alerts.append(sourceChip(source));
    all.append(sourceChip(source, { full: true }));
  });
  // The tier layer divides by this rate: when GitHub's sentence did not parse, say so up front.
  if (view.ready && !view.credit_usd_verified) {
    alerts.append(
      tag(`<span class="chip" title="GitHub's pricing page did not give the rate today; the tiers use the assumed one">
        <i class="dot stale"></i>Credit rate assumed
        <b class="dim" style="font-weight:400">1 credit = $${escapeHtml(view.credit_usd.toFixed(2))}</b>
      </span>`)
    );
  }
  alerts.hidden = !alerts.children.length;
  const live = counts.ok + counts.bad + counts.stale;
  const parts = [
    counts.bad ? `${counts.bad} failing` : "",
    counts.stale ? `${counts.stale} stale` : "",
    counts.ok ? `${counts.ok} of ${live} live ${counts.ok === 1 ? "source" : "sources"} current` : "",
    counts.retired ? `${counts.retired} archived` : "",
  ].filter(Boolean);
  $("#sources-summary").textContent = `Sources: ${parts.join(" · ") || "none read yet"}`;
}

/* ---------- one-of-several switches ----------
   Tier, patience and chart each pick one option from a few, which is what a radio group is —
   not tabs: there is no panel per option. Native radios give the arrow keys, the single tab
   stop and the screen-reader announcement for free; the label carries the look the buttons
   had. A switch re-renders the page, so focus is put back on the checked option. */
function radioGroup(box, name, options, pick) {
  const hadFocus = box.contains(document.activeElement);
  box.innerHTML = "";
  options.forEach((option) => {
    const label = tag(`<label class="${option.cls}">
      <input type="radio" name="${name}" value="${escapeHtml(option.value)}" ${option.checked ? "checked" : ""}>
      ${option.html}
    </label>`);
    label.querySelector("input").addEventListener("change", () => pick(option.value));
    box.append(label);
  });
  if (hadFocus) {
    const checked = box.querySelector("input:checked");
    if (checked) checked.focus({ preventScroll: true });
  }
}

/* ---------- tier switch ---------- */

function renderTierTabs(view) {
  const options = (view.budget_tiers || []).map((tier) => ({
    cls: "tier-tab",
    value: tier.id,
    checked: tier.id === state.tier,
    html: `<b>${escapeHtml(tier.name)}</b>
      <span class="tier-sub"><span>${Math.round(tier.credits / 1000)}K credits</span><span class="tier-sep" aria-hidden="true"> · </span><span>$${num((plan(tier.id) || {}).usd)}</span></span>`,
  }));
  radioGroup($("#tier-tabs"), "tier", options, (id) => {
    if (state.tier === id) return;
    state.tier = id;
    store(TIER_STORAGE_KEY, id);
    rerender();
  });

  const current = plan();
  // The provenance of the credit rate is a method question, not a header one.
  const twin = sameAsTierText(view);
  $("#tier-note").textContent = current
    ? `${num(current.credits)} credits a month · about $${num(current.usd)}${twin ? `. ${twin}` : ""}`
    : "";
}

/* Patience is the second switch, and it reads like the first: a name, and underneath it the
   number it stands for — the longest one task may take the worker and the subagent. The
   architect is never on this clock. */
const ceilingText = (minutes) => (minutes === null || minutes === undefined ? "any" : `${minutes} min`);

function renderPatienceTabs(view) {
  const box = $("#patience-tabs");
  if (!box) return;
  const options = (view.patience || []).map((level) => ({
    cls: "tier-tab",
    value: level.id,
    checked: level.id === state.patience,
    html: `<b>${escapeHtml(level.label)}</b>
      <span>${escapeHtml(
        level.worker === null ? "no limit on waiting" : `${ceilingText(level.worker)} a task`
      )}</span>`,
  }));
  radioGroup(box, "patience", options, (id) => {
    if (state.patience === id) return;
    state.patience = id;
    store(PATIENCE_STORAGE_KEY, id);
    rerender();
  });
}

/* ---------- verdict cards ---------- */

function copilotBadge(copilot) {
  if (!copilot) return '<span class="badge warn">not in Copilot</span>';
  return `<span class="badge ok">Copilot · $${copilot.input_usd}/$${copilot.output_usd} per 1M</span>`;
}

/* ---------- the clock: one time scale for the whole page ----------

   Minutes per task — the length of one loop — on one square-root scale shared by every card,
   so a one-minute task and a four-minute task stay apart and a fifteen-minute one still fits.
   The ticks are the patience ceilings: the limits a loop role has to beat. */
const CLOCK_MAX_MIN = 16;
const clockX = (minutes) => Math.min(1, Math.sqrt(Math.max(0, minutes) / CLOCK_MAX_MIN));

function clockTicks() {
  const values = new Set();
  ((state.view && state.view.patience) || []).forEach((p) => {
    if (p.worker) [p.worker / 2, p.worker].forEach((v) => values.add(v));
  });
  return [...values].sort((a, b) => a - b);
}

function clock(role, pick, ceiling, animate) {
  const minutes = loopMinutes(pick);
  const floorFrom = pick && pick.speed ? pick.speed.task_minutes_floor_from : null;
  const ticks = clockTicks()
    .map(
      (t) =>
        `<span class="tick ${t === ceiling ? "limit" : ""}" style="left:${(clockX(t) * 100).toFixed(1)}%">
           <em>${t}</em></span>`
    )
    .join("");
  if (minutes === null || minutes === undefined) {
    return `<div class="clock untimed">
      <div class="clock-head"><b>not timed</b><span>no time per task measured at this effort</span></div>
      <div class="clock-track">${ticks}</div>
    </div>`;
  }
  // The bar takes longer to fill the longer the real task is: the role that finishes first
  // lands first. Only on load and on a switch — never on the background refresh.
  const duration = Math.round(250 + 1100 * clockX(minutes));
  const limit =
    role === "architect"
      ? "a task — no limit: planned once"
      : ceiling === null || ceiling === undefined
      ? "a task — no limit set"
      : `a task — limit ${ceiling} min`;
  const value = `${floorFrom ? "≥ " : ""}${minutesFigure(pick)}`;
  return `<div class="clock ${floorFrom ? "floor" : ""}">
    <div class="clock-head"><b>${value}<small>min</small></b><span>${escapeHtml(
      floorFrom ? `a task — not timed; ${EFFORT_NAMES[floorFrom] || floorFrom} already takes this long` : limit
    )}</span></div>
    <div class="clock-track">
      <i class="clock-bar ${role === "architect" ? "free" : ""} ${animate ? "run" : ""}"
         style="--to:${(clockX(minutes) * 100).toFixed(1)}%;--dur:${duration}ms"></i>
      ${ticks}
    </div>
  </div>`;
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

function runCounters(root, animate) {
  root.querySelectorAll("[data-count]").forEach((el) => {
    const value = el.dataset.value === "" ? null : Number(el.dataset.value);
    countTo(el, el.dataset.count, value, animate);
  });
}

/* What a role is for, on its card: the task list used to be a tab of its own that repeated
   the three picks once per row. */
function useFor(view, roleId) {
  const tasks = (view.tasks || []).filter((task) => task.tier === roleId).map((task) => task.label);
  return `<p class="use-for">${tasks.length ? `<b>Use it for</b> ${escapeHtml(tasks.join(" · "))}` : ""}</p>`;
}

function renderVerdicts(view, animate) {
  // Bars are only readable against a common scale, and the board is the honest one: the
  // fastest model on it sets full width.
  const measured = view.candidates.map((c) => c.speed).filter(Boolean);
  view._scales = { speed: Math.max(1, ...measured.map((s) => s.tokens_per_second || 0)) };

  const box = $("#verdicts");
  const current = plan();
  box.innerHTML = "";
  const roles = (current && current.roles) || {};
  view.tiers.forEach((role) => {
    const slot = roles[role.id];
    if (!slot) return;
    const pick = slot.pick;
    if (!pick) {
      // An empty seat is an answer too: the server says which rule emptied it. While Copilot's
      // model list is unread nothing is decided yet, and the card says that instead.
      const limit =
        role.id !== "architect" && slot.ceiling_minutes !== null && slot.ceiling_minutes !== undefined
          ? `<p class="why aside">Loop limit at this patience: ${escapeHtml(ceilingText(slot.ceiling_minutes))} a task.</p>`
          : "";
      box.append(
        tag(`<article class="card ${role.id} empty" style="view-transition-name:card-${role.id}">
          <div class="role-band">
            <span class="role-name">${escapeHtml(role.name)}<span class="role-mode">${
              role.id === "subagent" ? "delegated" : "interactive"
            }</span></span>
            <span class="role-line">${escapeHtml(role.role)}</span>
          </div>
          <div class="pick-name dim">${view.pending ? "Not decided yet" : "No pick at this setting"}</div>
          <div class="card-text">
            <p class="why">${escapeHtml(slot.why || "")}</p>
            ${view.pending ? "" : limit}
          </div>
        </article>`)
      );
      return;
    }
    const effort =
      pick.effort === "default" ? "" : `<em class="pick-effort">${escapeHtml(pick.effort_label)}</em>`;
    const notes = [];
    const asides = [];
    if (slot.out_of_reach) {
      const reach = slot.out_of_reach;
      notes.push(
        `The best on the board is ${reach.label} at ${idx(reach.score)}, ` +
          `${credits(reach.per_task_credits)} credits a task — above this tier's ` +
          `${credits(reach.ceiling_credits)}-credit ceiling for planning.`
      );
    }
    if (role.id === "architect" && current && current.gaps && current.gaps.length) {
      // The one gap left between roles, said where the decision to escalate is made.
      const gap = current.gaps[0];
      const verdict =
        gap.verdict === "steep"
          ? "escalate only when the worker fails"
          : gap.verdict === "bargain"
          ? "cheap enough to start here"
          : "a fair trade";
      asides.push(
        `Over the worker: +${gap.delta_score_pp} points for ×${gap.cost_factor} the price ` +
          `(${usd(gap.usd_per_pp)} a point) — ${verdict}.`
      );
    }
    if (role.id === "worker" && slot.quick) {
      const quick = slot.quick;
      asides.push(
        `Renames, commit messages, “where is this”: ${quick.effort_label} — ` +
          `${timeText(quick)}${quick.task_minutes_floor_from ? " (not timed; a lower bound)" : ""}, ` +
          `${credits(quick.per_task_credits)} credits a task.`
      );
    }
    if (role.id === "subagent" && slot.under_bar) {
      notes.push(
        `Under the agentic bar: nothing at ${idx(slot.bar.score)} or more finishes within this patience.`
      );
    }
    if (slot.drift_replaced) {
      notes.push(`Drift veto: ${slot.drift_replaced} scores as well but is sliding on AI Stupid Level.`);
    }
    if (role.id === "worker") {
      const shared = sharedPickText(roles, pick);
      if (shared) asides.push(shared);
    }
    box.append(
      tag(`<article class="card ${role.id}" style="view-transition-name:card-${role.id}">
        <div class="role-band">
          <span class="role-name">${escapeHtml(role.name)}<span class="role-mode">${
            role.id === "subagent" ? "delegated" : "interactive"
          }</span></span>
          <span class="role-line">${escapeHtml(role.role)}</span>
        </div>
        <div class="pick-name">${escapeHtml(pick.label.split(" · ")[0])}${effort}</div>
        ${clock(role.id, pick, slot.ceiling_minutes, animate)}
        <div class="metrics">
          ${
            role.id === "subagent"
              ? `<div class="metric"><b>${idx(slot.agentic_score)}</b><span>Agentic</span></div>`
              : `<div class="metric"><b>${idx(pick.score)}</b><span>Intelligence</span></div>`
          }
          <div class="metric"><b data-count="card-${role.id}-task" data-value="${slot.per_task_credits ?? ""}"></b><span>credits / task</span></div>
          ${
            role.id === "subagent"
              ? `<div class="metric"><b data-count="card-${role.id}-extra" data-value="${slot.extra_per_day ?? ""}"></b><span>extra index ${slot.extra_per_day === 1 ? "task" : "tasks"} / day</span></div>`
              : `<div class="metric"><b data-count="card-${role.id}-month" data-value="${slot.month_credits ?? ""}"></b><span>base credits / mo</span></div>`
          }
        </div>
        ${useFor(view, role.id)}
        <div class="card-text">
          <p class="why">${escapeHtml(slot.why || "")}</p>
          ${notes.map((note) => `<p class="note">${escapeHtml(note)}</p>`).join("")}
          ${asides.map((aside) => `<p class="why aside">${escapeHtml(aside)}</p>`).join("")}
          ${agentRunLine(slot.agent_run, view)}
          ${eddaLink(pick.key)}
        </div>
        ${propertyRows(pick, view)}
      </article>`)
    );
  });
  runCounters(box, animate);

  $("#showing-all-note").hidden = !view.showing_all;
  renderBenchmarkNote(view);
  renderPricingNote(view);
  renderModelNote();

  const tier = plan();
  const level = (view.patience || []).find((p) => p.id === state.patience);
  const where = tier
    ? `Sized inside the ${tier.name} tier at ${level ? level.label.toLowerCase() : state.patience} patience`
    : "";
  // The pending message is the verdict while Copilot's model list is unread — a render must
  // not replace it with a sizing sentence about picks that do not exist.
  $("#verdict-sub").textContent = view.pending
    ? "Waiting for GitHub Copilot's model list: until it is read, no model is recommended. " +
      "This page reloads itself every 5 minutes."
    : !view.ready
    ? "Collecting from the sources — this page reloads itself every 5 minutes."
    : !tier
    ? ""
    : tier.base_day_complete === false
    ? `${where}: ${credits(tier.day_credits)} credits a day. A seat is empty, so no spare capacity is claimed.`
    : `${where}: ${credits(tier.day_credits)} credits a day, ${credits(tier.spare_day_credits)} of them spare for more runs.`;
}

/* One sentence for the worker when its model serves another role too: the exact same variant
   (one setting, two roles) said apart from the same model at another effort. */
function sharedPickText(roles, pick) {
  const exact = (id) => roles[id] && roles[id].pick && candidateId(roles[id].pick) === candidateId(pick);
  const sibling = (id) =>
    roles[id] && roles[id].pick && roles[id].pick.key === pick.key && !exact(id) ? roles[id].pick : null;
  const parts = [];
  if (exact("subagent")) {
    parts.push(
      `Use ${pick.label} for both loops. It wins on intelligence for interactive work and on ` +
        "agentic performance for delegation."
    );
  }
  if (exact("architect")) {
    parts.push(`Same model and effort as the architect at this tier — one answer, not two.`);
  }
  const others = ["architect", "subagent"]
    .map((id) => [id, sibling(id)])
    .filter(([, other]) => other)
    .map(([id, other]) => `the ${id} runs it at ${other.effort_label}`);
  if (others.length) {
    parts.push(`Same model, other effort: ${others.join("; ")}.`);
  }
  return parts.join(" ");
}

/* Two tiers that seat the same three variants differ only in how much more of them a day buys.
   Said beside the tier switch, one example per role, "or" between them: the spare is spent on
   one role at a time, not all three. */
function spareText(current) {
  const extra = current.extra_per_day || {};
  const options = [
    extra.worker !== undefined && `${num(extra.worker)} more worker tasks`,
    extra.subagent !== undefined && `${num(extra.subagent)} extra subagent index tasks`,
    extra.architect !== undefined && `${num(extra.architect)} more plans`,
  ].filter(Boolean);
  return options.join(", or ");
}

function samePicks(a, b) {
  const ids = (p) =>
    ["architect", "worker", "subagent"].map((role) => {
      const pick = p && p.roles && p.roles[role] && p.roles[role].pick;
      return pick ? candidateId(pick) : "";
    });
  const left = ids(a);
  const right = ids(b);
  return left.every(Boolean) && left.every((id, i) => id === right[i]);
}

function sameAsTierText(view) {
  const current = plan();
  if (!current || current.pending) return "";
  const twins = (view.budget_tiers || [])
    .filter((tier) => tier.id !== state.tier && samePicks(current, plan(tier.id)))
    .map((tier) => tier.name);
  if (!twins.length) return "";
  const spare = spareText(current);
  return (
    `Same three picks as ${twins.join(" and ")} at this patience; the difference is spare capacity` +
    (spare ? ` — here each day also buys ${spare}.` : ".")
  );
}

/* The pick as a coding agent, in the same words on all three cards: its own run, or — when
   Artificial Analysis did not run it at this effort — the nearest effort of the same model that
   it did run, named with its harness. Never an estimate. No line while the source is unread. */
function agentRunLine(run, view) {
  if (!run) return "";
  const agents = view.coding_agents || {};
  const title =
    `Artificial Analysis Coding Agent Index v${agents.benchmark_version || "?"}: one whole task, ` +
    "run alone in that harness. Wall time is a longer clock than the loop above.";
  const numbers = (r) =>
    `<b>${idx(r.score)}</b> · <b>${credits(r.per_run_credits)}</b> credits · <b>${escapeHtml(
      minutesText(r.wall_minutes)
    )}</b> a run`;
  const where = (r) => `${escapeHtml(r.effort_label)} (${escapeHtml(r.harness_label)})`;
  let text;
  if (run.exact) {
    text = `As a coding agent: ${where(run)} — ${numbers(run)}.`;
  } else if (run.run) {
    text =
      `Not run as a coding agent at ${escapeHtml(run.asked_effort_label)}. ` +
      `Nearest: ${where(run)} — ${numbers(run)}.`;
  } else {
    text = "Not run as a coding agent.";
  }
  return `<p class="agent-run" title="${escapeHtml(title)}">${text}</p>`;
}

const firstAnswer = (candidate) => (candidate && candidate.speed ? candidate.speed.first_answer_seconds : null);

/* A model GitHub already sells can arrive before its price does: Artificial Analysis times
   and scores a release on day one and prices it days later. Until then it cannot be planned,
   and the page says so instead of letting it look forgotten. */
function renderPricingNote(view) {
  // Only models with no priced variant at all: an old model whose low effort was never priced
  // is not waiting for anything, and "not priced yet" would be a false promise about it.
  const pricedKeys = new Set(view.candidates.filter((c) => c.priced).map((c) => c.key));
  const fresh = [];
  const never = [];
  const seen = new Set();
  (view.unpriced || []).forEach((u) => {
    if (pricedKeys.has(u.key) || seen.has(u.key)) return;
    seen.add(u.key);
    const name = u.label.split(" · ")[0];
    const days = u.released ? (Date.now() - new Date(u.released).getTime()) / 86400000 : Infinity;
    (days <= 30 ? fresh : never).push(name);
  });
  const verdict = fresh.length
    ? `Not priced yet: ${fresh.join(", ")}. Artificial Analysis has scored and timed ` +
      `${fresh.length > 1 ? "them" : "it"} but not published a cost per task, so ` +
      `${fresh.length > 1 ? "they cannot" : "it cannot"} be planned into a tier yet — listed under All models, ` +
      `and joining the roles as soon as the price lands.`
    : "";
  const value = [
    verdict,
    never.length ? `Scored but never priced by Artificial Analysis, so off this chart: ${never.join(", ")}.` : "",
  ]
    .filter(Boolean)
    .join(" ");
  [["#pricing-note", verdict], ["#unpriced-note", value]].forEach(([sel, text]) => {
    const el = $(sel);
    if (!el) return;
    el.hidden = !text;
    el.textContent = text;
  });
}

/* A re-baselined benchmark is the single change most likely to make this page look broken:
   the board shrinks, every score drops, and nothing on the page says why. It gets a line of
   its own for as long as the previous version is still in living memory. */
function renderBenchmarkNote(view) {
  const note = $("#benchmark-note");
  if (!note) return;
  const history = view.benchmark_history || [];
  note.hidden = history.length < 2;
  if (history.length < 2) return;

  const current = history[history.length - 1];
  const previous = history[history.length - 2];
  const since = new Date(current.first_seen);
  const days = Math.round((Date.now() - since.getTime()) / 86400000);
  if (days > 45) {
    note.hidden = true;
    return;
  }
  const top = Math.max(...view.candidates.map((candidate) => candidate.score));
  note.textContent =
    `Intelligence Index v${current.version} replaced v${previous.version} on ` +
    `${since.toLocaleDateString("en-GB", { day: "numeric", month: "short" })} — top score now ` +
    `${top.toFixed(1)}, and scores either side of that date are not the same measurement.`;
}

/* The card foot is a property sheet, not a bag of chips.

   Chips wrapped differently in every card — two lines here, one there — so nothing lined up
   and two models could not be read against each other. These rows are fixed in number and
   order, and a missing value keeps its row, because an absent line is what breaks a column
   scan. The two bars are the only ornament, and they carry the one thing this page could
   not say until now: how long you sit there. */
function bar(fraction, tone) {
  const width = Math.max(2, Math.min(100, Math.round(fraction * 100)));
  return `<span class="meter"><i class="${tone}" style="width:${width}%"></i></span>`;
}

function terminalBenchLabel(view) {
  return (view && view.terminal_bench_label) || "Terminal-Bench";
}

function frontierCodeLabel(view) {
  return (view && view.frontiercode_label) || "FrontierCode-AA 2.0";
}

function propertyRows(pick, view) {
  const speed = pick.speed || {};
  const scales = view._scales || { speed: 1 };
  const copilot = pick.copilot;
  const borrowed =
    speed.tokens_per_second && speed.measured_effort && speed.measured_effort !== pick.effort
      ? ` <span class="dim">at ${escapeHtml(speed.measured_effort)}</span>`
      : "";

  const rows = [
    speed.tokens_per_second
      ? [
          "types",
          `<b class="cyan">${Math.round(speed.tokens_per_second)}</b> tok/s${borrowed}`,
          bar(speed.tokens_per_second / scales.speed, "cyan-fill"),
        ]
      : ["types", '<span class="dim">not measured</span>', ""],
    speed.first_answer_seconds
      ? ["first answer", `${secs(speed.first_answer_seconds)} before it starts`, ""]
      : ["first answer", '<span class="dim">not measured</span>', ""],
    [
      "terminal",
      pick.terminal_bench === null || pick.terminal_bench === undefined
        ? '<span class="dim">not run</span>'
        : `${pick.terminal_bench.toFixed(1)}% <span class="dim">${escapeHtml(terminalBenchLabel(view))}</span>`,
      "",
    ],
    [
      "automation",
      pick.automation_bench === null || pick.automation_bench === undefined
        ? '<span class="dim">not run</span>'
        : `${pick.automation_bench.toFixed(1)}% <span class="dim">AutomationBench</span>`,
      "",
    ],
    /* Coding context only: no role is chosen on it. A zero is a score, null is not run. */
    [
      "frontiercode",
      pick.frontiercode === null || pick.frontiercode === undefined
        ? '<span class="dim">not run</span>'
        : `${pick.frontiercode.toFixed(1)}% <span class="dim">${escapeHtml(frontierCodeLabel(view))}</span>`,
      "",
    ],
    [
      "per task",
      `${usd(pick.cost_usd)}${
        pick.output_tokens ? ` · ${num(pick.output_tokens)} tokens out` : ""
      }`,
      "",
    ],
    [
      "copilot",
      copilot
        ? `$${copilot.input_usd} / $${copilot.output_usd} per 1M`
        : '<span class="dim">not sold to us</span>',
      "",
    ],
  ];

  return `<dl class="props">${rows
    .map(
      ([label, value, meter]) =>
        `<dt>${label}</dt><dd><span class="val">${value}</span>${meter}</dd>`
    )
    .join("")}</dl>`;
}

/* ---------- monthly budget ---------- */

function referenceText(current) {
  const total =
    `The shortlist chosen on merit alone would cost ${credits(current.reference_credits)} credits a month — ` +
    `${current.reference_used_pct}% of the tier`;
  const missed = Object.entries(current.reference || {}).filter(([, ref]) => ref && !ref.picked);
  const named = (pairs) =>
    pairs
      .map(([role, ref]) => {
        const actual = current.roles[role] && current.roles[role].pick;
        return `the ${role} runs ${actual ? actual.label : "nothing"} instead of ${ref.label}`;
      })
      .join("; ");
  switch (current.reference_limited_by) {
    case null:
    case undefined:
      return `${total}, and it is what you run: the budget is not what decides your models.`;
    case "tier":
      return `${total}. At ${current.name} the budget, not the benchmark, picks your models: ${named(missed)}.`;
    case "share": {
      const short = missed.filter(([, ref]) => !ref.fits_share);
      const detail = short
        .map(
          ([role, ref]) =>
            `the ${role}'s share allows ${credits(ref.share_per_task_credits)} credits a task and ` +
            `${ref.label} costs ${credits(ref.per_task_credits)}`
        )
        .join("; ");
      return `${total}, so the month fits — but ${detail}. The share, not the tier total, changed that pick: ${named(short)}.`;
    }
    default:
      return (
        `${total}, and each role's share affords it, yet ${named(missed)}: the plan's rules — the ` +
        "architect's bounds and the patience limit — chose otherwise."
      );
  }
}

function renderBudget(view, animate) {
  const current = plan();
  if (!current) return;
  const assumptions = view.assumptions;
  const day = current.day_credits || 0;
  const base = Math.min(current.base_day_credits || 0, day);
  const used = day ? (100 * base) / day : 0;

  const title = $("#budget-title");
  title.innerHTML = `${escapeHtml(current.name)}: <span data-count="budget-day" data-value="${
    current.day_credits
  }"></span> credits a working day`;
  runCounters(title, animate);

  const fill = $("#budget-fill");
  fill.style.width = `${Math.min(100, used)}%`;
  fill.className = used > 100 ? "over" : "";

  const options = spareText(current);
  $("#budget-verdict").textContent = current.pending
    ? "No model is sized yet: GitHub Copilot's model list has not been read, so nothing says which models we can start."
    : current.base_day_complete === false
    ? `A seat on the base day is empty at this setting, so no base day is costed and no spare capacity ` +
      `is claimed. ${referenceText(current)}`
    : `${num(assumptions.tasks_per_day)} tasks — the base day the models are sized on — take ` +
      `${credits(current.base_day_credits)} of the ${credits(day)} credits (${used.toFixed(0)}%). ` +
      (options
        ? `The other ${credits(current.spare_day_credits)} are there to be used: each day they buy ` +
          `${options}. Unused credits buy nothing. `
        : "") +
      referenceText(current);

  const body = $("#budget-table tbody");
  body.innerHTML = "";
  view.tiers.forEach((role) => {
    const slot = current.roles[role.id];
    if (!slot) return;
    const label = slot.pick ? slot.pick.label : current.pending ? "—" : "No pick";
    const baseTasks = assumptions.tasks_by_role[role.id];
    const perDay =
      slot.month_credits === undefined ? "—" : credits(slot.month_credits / assumptions.working_days);
    body.append(
      tag(`<tr>
        <td><span class="tier-chip ${role.accent}">${escapeHtml(role.name)}</span></td>
        <td class="pick-cell">${escapeHtml(label)}</td>
        <td class="num">${credits(slot.per_task_credits)}</td>
        <td class="num">${baseTasks === undefined ? "—" : num(baseTasks / assumptions.working_days)}</td>
        <td class="num">${perDay}</td>
        <td class="num cyan">${
          slot.extra_per_day === undefined
            ? "—"
            : `+${num(slot.extra_per_day)}${role.id === "subagent" ? ' <span class="dim">index tasks</span>' : ""}`
        }</td>
      </tr>`)
    );
  });

  renderVerdictChange();

  $("#budget-assumptions").textContent =
    `A tier is ${assumptions.working_days} working days of credits, to be used up — credits left at the ` +
    `end of the month pool back and buy nothing. The models are sized on a base day of ` +
    `${assumptions.tasks_per_day} agent tasks (${num(assumptions.tasks_by_role.architect / assumptions.working_days)} planning, ` +
    `${num(assumptions.tasks_by_role.worker / assumptions.working_days)} ordinary), ×${assumptions.overhead} for chat and ` +
    `retries, split ${Math.round(assumptions.budget_shares.architect * 100)}/` +
    `${Math.round(assumptions.budget_shares.worker * 100)} between the architect and the worker — the smallest day worth ` +
    `planning for, not a forecast. What the day buys past it is shown per role, as if spent on that ` +
    `role alone, ×${assumptions.overhead} included; past the patience limit money buys more runs in ` +
    `parallel, not a better loop model. A task is one Artificial Analysis Intelligence Index task, ` +
    `averaged over its evaluations. The worker and the subagent are the loops, so at this patience a ` +
    `variant that takes longer than ${ceilingText((assumptions.patience[state.patience] || {}).worker)} ` +
    `per task cannot take either — the architect is exempt, because a plan is made once and on purpose. ` +
    `Code completions are not billed in credits, so they are not counted here.`;
}

/* ---------- recent verdict change ----------
   The verdict log (/api/recommendations) records a decision whenever a pick or its price moves.
   This compares model and effort per role, an empty seat included, for the selected tier and
   patience, and names the newest real switch. A record without this tier and patience, or
   without a role, is skipped for it — nothing is inferred for older records. The log holds the
   default board only, so the fold-out is hidden while the full board is open. */
const VERDICT_LOG_DAYS = 60;
const ROLE_IDS = ["architect", "worker", "subagent"];

async function loadVerdictLog() {
  const response = await fetch(`/api/recommendations?days=${VERDICT_LOG_DAYS}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const body = await response.json();
  state.verdictLog = { at: Date.now(), points: body.points || [] };
}

function seatsOf(record, tier, patience) {
  const seats = record.plans && record.plans[tier] && record.plans[tier][patience];
  if (!seats || typeof seats !== "object") return null;
  return ROLE_IDS.some((role) => role in seats) ? seats : null;
}

const seatId = (seat) => (seat ? `${seat.key}|${seat.effort}` : "");
const seatLabel = (seat) => (seat ? seat.label : "no pick");
const longDate = (iso) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

function renderVerdictChange() {
  const fold = $("#verdict-change");
  const body = $("#verdict-change-body");
  if (!fold || !body) return;
  fold.hidden = state.showAll;
  if (state.showAll || !fold.open) return;
  const stale = !state.verdictLog || Date.now() - state.verdictLog.at > 5 * 60 * 1000;
  if (stale) {
    if (!state.verdictLog) body.textContent = "Reading the verdict log…";
    loadVerdictLog().then(renderVerdictChange, () => {
      body.textContent = "The verdict log could not be read just now.";
    });
    if (!state.verdictLog) return;
  }
  const current = plan();
  const where = current ? `${current.name} · ${(patienceLevel() || {}).label || state.patience}` : state.tier;
  const records = state.verdictLog.points
    .map((record) => ({ at: record.captured_at, seats: seatsOf(record, state.tier, state.patience) }))
    .filter((record) => record.seats);
  if (!records.length) {
    body.textContent = `The verdict log holds no record for ${where} in the last ${VERDICT_LOG_DAYS} days.`;
    return;
  }
  for (let i = records.length - 1; i > 0; i -= 1) {
    const before = records[i - 1].seats;
    const after = records[i].seats;
    const moved = ROLE_IDS.filter(
      (role) => role in before && role in after && seatId(before[role]) !== seatId(after[role])
    );
    if (moved.length) {
      body.textContent =
        `On ${longDate(records[i].at)}, at ${where}: ` +
        moved.map((role) => `the ${role} went from ${seatLabel(before[role])} to ${seatLabel(after[role])}`).join("; ") +
        ". Each role is compared on model and effort; a price change alone is not a switch.";
      return;
    }
  }
  body.textContent =
    `No role changed model or effort at ${where} in the ${records.length} ` +
    `${records.length === 1 ? "verdict" : "verdicts"} recorded since ${longDate(records[0].at)} ` +
    `(the log keeps the last ${VERDICT_LOG_DAYS} days here).`;
}

/* ---------- the map: intelligence against cost, time or tokens ----------

   Three charts, one frame, the way Artificial Analysis draws them: intelligence up, a
   measure of expense across, a split in each axis, and the top-left quadrant — smarter and
   cheaper, or smarter and quicker — tinted as the place to shop. The dotted line is the Pareto
   line: the variants nothing else beats on both axes at once.

   The board is what we can start. The rest of the market can be drawn behind it for scale,
   as hollow grey dots that never move the Pareto line and never enter a role.

   Switching charts moves the dots rather than redrawing them: each point is a group that
   keeps its identity between renders, and its position is a CSS transform, so the browser
   animates the move. The eye follows one model from cheap-but-slow to fast-but-dear. */

const EFFORT_RANK = { low: 0, medium: 1, high: 2, xhigh: 3, max: 4 };
const EFFORT_NAMES = { low: "Low", medium: "Medium", high: "High", xhigh: "Extra High", max: "Max" };
const loopMinutes = (c) => (c && c.speed ? c.speed.task_minutes : c && c.task_minutes !== undefined ? c.task_minutes : null);

/* Seconds decide a patience limit, minutes are for reading. Rounded to a tenth, 182 seconds
   reads "3.0 min" yet fails the 3-minute limit; within six seconds of a limit the minutes get
   two decimals, so the number shown agrees with the verdict. */
function timing(c) {
  if (!c) return { seconds: null, minutes: null, floor: null };
  const speed = c.speed || c;
  return {
    seconds: speed.task_seconds ?? null,
    minutes: speed.task_minutes ?? null,
    floor: speed.task_minutes_floor_from || null,
  };
}

function nearLimit(seconds) {
  return ((state.view && state.view.patience) || []).some(
    (p) => p.worker && seconds !== p.worker * 60 && Math.abs(seconds - p.worker * 60) < 6
  );
}

function minutesFigure(c) {
  const { seconds, minutes } = timing(c);
  if (seconds !== null && nearLimit(seconds)) return (seconds / 60).toFixed(2);
  if (minutes === null) return null;
  return minutes < 10 ? minutes.toFixed(1) : `${Math.round(minutes)}`;
}

/* "1.4 min", "3.03 min", or "≥ 2.1 min" for a time borrowed from a lower effort. */
function timeText(c) {
  const figure = minutesFigure(c);
  if (figure === null) return "—";
  return `${timing(c).floor ? "≥ " : ""}${figure} min`;
}

const shortTokens = (v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : `${Math.round(v)}`);
const minutesText = (v) => (v === null || v === undefined ? "—" : `${v < 10 ? v.toFixed(1) : Math.round(v)} min`);

function patienceLevel() {
  return ((state.view && state.view.patience) || []).find((p) => p.id === state.patience) || null;
}

const MAPS = {
  cost: {
    tab: "Cost per task",
    title: "Intelligence against cost per task",
    axis: "COST OF ONE INDEX TASK (USD, LOG SCALE)",
    log: true,
    x: (c) => (c.cost_usd > 0 ? c.cost_usd : null),
    ticks: [0.005, 0.01, 0.03, 0.1, 0.3, 1, 3, 10],
    fmt: (v) => (v < 0.1 ? `$${v.toFixed(3).replace(/0+$/, "")}` : `$${v < 1 ? v.toFixed(2) : v}`),
    split: () => ({ x: 1, label: "$1 a task" }),
    corner: "smarter and cheaper",
    sub: () =>
      "What one Intelligence Index task costs, per effort level. Left of $1 and above the middle " +
      "is where the value is. The loop roles live there; the architect may sit to the right on purpose. " +
      "Each half of the cost axis has its own scale, so $1 sits in the middle.",
  },
  time: {
    tab: "Time per task",
    title: "Intelligence against time per task",
    axis: "TIME PER TASK (MINUTES)",
    log: false,
    x: (c) => loopMinutes(c),
    fmt: (v) => `${v}`,
    split: (domain) => {
      const level = patienceLevel();
      if (level && level.worker !== null) {
        return { x: level.worker, label: `worker ≤ ${level.worker} min` };
      }
      const middle = Math.round((domain[0] + domain[1]) / 2);
      return { x: middle, label: `${middle} min` };
    },
    corner: "smarter and quicker",
    sub: () => {
      const level = patienceLevel();
      return (
        "How long one task takes — decode time, reasoning included. You iterate with the worker, and " +
        "the architect waits on the subagent, so this is the length of every loop; the architect plans " +
        "once and may take its time. " +
        (level && level.worker !== null
          ? `The split is the limit at ${level.label.toLowerCase()} patience; each half of the axis has its own scale.`
          : "No patience limit is set, so the split is the middle of the range.")
      );
    },
  },
  agentic: {
    tab: "Agentic",
    title: "Agentic evaluations against cost per task",
    yAxis: "AGENTIC (AUTOMATIONBENCH + TERMINAL-BENCH)",
    y: (c) => agentic(c),
    axis: "COST OF ONE INDEX TASK (USD, LOG SCALE)",
    log: true,
    x: (c) => (c.cost_usd > 0 ? c.cost_usd : null),
    ticks: [0.005, 0.01, 0.03, 0.1, 0.3, 1, 3, 10],
    fmt: (v) => (v < 0.1 ? `$${v.toFixed(3).replace(/0+$/, "")}` : `$${v < 1 ? v.toFixed(2) : v}`),
    split: () => ({ x: 1, label: "$1 a task" }),
    corner: "better agent, cheaper",
    sub: () =>
      `The subagent's chart: the mean of AutomationBench and ${terminalBenchLabel(state.view)} — multi-step work ` +
      "across tools and a terminal — against what one index task costs. Only variants scored on both " +
      "appear. Each half of the cost axis has its own scale, so $1 sits in the middle.",
  },
  tokens: {
    tab: "Output tokens per task",
    title: "Intelligence against output tokens per task",
    axis: "OUTPUT TOKENS PER INDEX TASK (LOG SCALE)",
    log: true,
    x: (c) => (c.output_tokens > 0 ? c.output_tokens : null),
    ticks: [1000, 3000, 10000, 30000, 100000, 300000],
    fmt: shortTokens,
    split: (domain) => {
      const middle = Math.pow(10, (Math.log10(domain[0]) + Math.log10(domain[1])) / 2);
      const nice = Number(middle.toPrecision(1));
      return { x: nice, label: `${shortTokens(nice)} tokens` };
    },
    corner: "smarter with fewer words",
    sub: () =>
      "How many tokens a model writes to finish one task, reasoning included — the thing both the " +
      "bill and the clock are made of. Fewer tokens for the same score is efficiency you pay for twice.",
  },
};

function renderMapTabs() {
  const box = $("#map-tabs");
  if (!box) return;
  const options = Object.entries(MAPS).map(([id, map]) => ({
    cls: "map-tab",
    value: id,
    checked: state.map === id,
    html: escapeHtml(map.tab),
  }));
  radioGroup(box, "map", options, (id) => {
    state.map = id;
    store("kvasir.map", state.map);
    hideTip();
    renderMapTabs();
    renderMap(state.view);
  });
}

function paretoOf(points) {
  const ordered = [...points].sort((a, b) => a.x - b.x || b.score - a.score);
  const out = [];
  let best = -Infinity;
  ordered.forEach((p) => {
    if (p.score > best) {
      out.push(p);
      best = p.score;
    }
  });
  return out;
}

function renderMap(view) {
  const svg = $("#scatter");
  if (!svg || !view) return;
  const map = MAPS[state.map] || MAPS.cost;
  $("#map-title").textContent = map.title;
  $("#map-sub").textContent = map.sub();
  const W = 1000;
  const H = 520;
  const pad = { l: 62, r: 24, t: 26, b: 58 };

  // The y axis is the Intelligence Index unless the chart names its own (the agentic one).
  const yOf = map.y || ((c) => c.score);
  const drawn = (p) => p.x !== null && p.x !== undefined && p.score !== null && p.score !== undefined;
  const board = view.candidates
    .map((c) => ({ c, id: candidateId(c), x: map.x(c), score: yOf(c) }))
    .filter(drawn);
  const market = state.market
    ? (view.market || [])
        .map((m) => ({ c: m, id: `market|${m.key}`, x: map.x(m), score: yOf(m), ghost: true }))
        .filter(drawn)
    : [];
  const all = [...board, ...market];
  if (!all.length) {
    svg.innerHTML = "";
    return;
  }

  // The split sits in the middle of both axes, so the four quadrants are four real areas and
  // the attractive one is a quarter of the chart, not a sliver. On y that is the middle of the
  // range, as on the source's own charts. On x each half of the axis is scaled on its own —
  // minimum to split on the left, split to maximum on the right — because a fixed split ($1,
  // the worker's limit) would otherwise land wherever the data happens to put it: at 75% of
  // the width for cost, at 30% for time. The subtitle says so; ordering is never changed.
  const xs = all.map((p) => p.x);
  const ys = all.map((p) => p.score);
  const tf = (v) => (map.log ? Math.log10(v) : v);
  const rawLo = Math.min(...xs);
  const rawHi = Math.max(...xs);
  const domain = [rawLo, rawHi];
  const split = map.split(domain);
  const lo = map.log ? tf(Math.min(rawLo, split.x)) - 0.12 : 0;
  const hi = map.log ? tf(Math.max(rawHi, split.x)) + 0.12 : Math.max(rawHi, split.x) * 1.06;
  const sp = Math.min(Math.max(tf(split.x), lo + 1e-6), hi - 1e-6);
  const half = (W - pad.l - pad.r) / 2;
  const sx = (v) => {
    const u = tf(v);
    return u <= sp ? pad.l + ((u - lo) / (sp - lo)) * half : pad.l + half + ((u - sp) / (hi - sp)) * half;
  };
  const y0 = Math.floor((Math.min(...ys) - 2) / 5) * 5;
  const y1 = Math.ceil((Math.max(...ys) + 2) / 5) * 5;
  const sy = (v) => H - pad.b - ((v - y0) / (y1 - y0)) * (H - pad.t - pad.b);
  const ySplit = Math.round((y0 + y1) / 2);

  const parts = [];
  // Quadrants first, so everything else sits on them.
  const qx = pad.l + half;
  const qy = sy(ySplit);
  parts.push(`<rect class="quad-best" x="${pad.l}" y="${pad.t}" width="${qx - pad.l}" height="${qy - pad.t}"/>`);
  parts.push(`<rect class="quad-worst" x="${qx}" y="${qy}" width="${W - pad.r - qx}" height="${H - pad.b - qy}"/>`);
  parts.push(`<text x="${pad.l + 10}" y="${pad.t + 18}" class="quad-label">${escapeHtml(map.corner)}</text>`);

  // Grid and ticks — per half, since each half has its own scale.
  const ticks = map.log
    ? map.ticks.filter((t) => tf(t) >= lo && tf(t) <= hi)
    : (() => {
        const out = [];
        const stepLeft = split.x <= 3 ? 0.5 : split.x <= 8 ? 1 : 2;
        for (let t = 0; t < split.x - 1e-9; t += stepLeft) out.push(Number(t.toFixed(2)));
        const right = hi - split.x;
        const stepRight = right > 30 ? 10 : right > 12 ? 5 : right > 5 ? 2 : 1;
        out.push(split.x);
        const first = Math.ceil((split.x + stepRight / 2) / stepRight) * stepRight;
        for (let t = first; t <= hi; t += stepRight) out.push(Number(t.toFixed(2)));
        return out;
      })();
  ticks.forEach((tick) => {
    const x = sx(tick);
    parts.push(`<line x1="${x}" y1="${pad.t}" x2="${x}" y2="${H - pad.b}" class="grid"/>`);
    parts.push(`<text x="${x}" y="${H - pad.b + 22}" class="tick-label" text-anchor="middle">${escapeHtml(map.fmt(tick))}</text>`);
  });
  for (let score = y0; score <= y1; score += 5) {
    const y = sy(score);
    parts.push(`<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" class="grid"/>`);
    parts.push(`<text x="${pad.l - 12}" y="${y + 4}" class="tick-label" text-anchor="end">${score}</text>`);
  }
  // The splits, named where they meet the axis.
  parts.push(`<line x1="${qx}" y1="${pad.t}" x2="${qx}" y2="${H - pad.b}" class="split"/>`);
  parts.push(`<line x1="${pad.l}" y1="${qy}" x2="${W - pad.r}" y2="${qy}" class="split"/>`);
  parts.push(`<text x="${qx + 6}" y="${H - pad.b - 8}" class="split-label">${escapeHtml(split.label)}</text>`);
  if (split.second !== undefined && split.second !== null) {
    const x2 = sx(split.second);
    parts.push(`<line x1="${x2}" y1="${pad.t}" x2="${x2}" y2="${H - pad.b}" class="split second"/>`);
    parts.push(`<text x="${x2 + 6}" y="${H - pad.b - 24}" class="split-label">${escapeHtml(split.secondLabel)}</text>`);
  }
  parts.push(`<text x="${pad.l - 44}" y="${(pad.t + H - pad.b) / 2}" class="axis-label" transform="rotate(-90 ${pad.l - 44} ${(pad.t + H - pad.b) / 2})" text-anchor="middle">${escapeHtml(map.yAxis || "INTELLIGENCE INDEX")}</text>`);
  parts.push(`<text x="${(pad.l + W - pad.r) / 2}" y="${H - 10}" class="axis-label" text-anchor="middle">${escapeHtml(map.axis)}</text>`);

  // Pareto line over the board only — what we can actually start — and only over measured
  // points: a variant drawn at its lower-bound time is an estimate, not a place on the line.
  const front = paretoOf(board.filter((p) => !(state.map === "time" && p.c.speed && p.c.speed.task_minutes_floor_from)));
  if (front.length > 1) {
    parts.push(`<polyline class="pareto" points="${front.map((p) => `${sx(p.x)},${sy(p.score)}`).join(" ")}"/>`);
  }
  // Family lines: one model's efforts in order, drawn under the dots.
  families(view).forEach((family) => {
    const hue = familyHue(family.key);
    if (!hue) return;
    const path = family.variants
      .map((v) => ({ v, x: map.x(v), y: yOf(v) }))
      .filter((p) => p.x !== null && p.x !== undefined && p.y !== null && p.y !== undefined)
      .map((p) => `${sx(p.x)},${sy(p.y)}`);
    if (path.length > 1) parts.push(`<polyline points="${path.join(" ")}" fill="none" style="stroke:${hue}" stroke-width="2" opacity=".85"/>`);
  });
  svg.querySelectorAll(":scope > :not(g.pts)").forEach((el) => el.remove());
  svg.insertAdjacentHTML("afterbegin", parts.join(""));

  // Points: persistent groups, moved by transform.
  let layer = svg.querySelector("g.pts");
  if (!layer) {
    layer = document.createElementNS("http://www.w3.org/2000/svg", "g");
    layer.setAttribute("class", "pts");
    svg.append(layer);
  } else {
    svg.append(layer); // keep it on top of the freshly drawn frame
  }
  const picks = {};
  const current = plan();
  Object.entries((current && current.roles) || {}).forEach(([role, slot]) => {
    if (slot.pick && !(candidateId(slot.pick) in picks)) picks[candidateId(slot.pick)] = role;
  });
  const onFront = new Set(front.map((p) => p.id));
  const efforts = {};
  view.candidates.forEach((c) => (efforts[c.key] = (efforts[c.key] || 0) + 1));
  const colour = { architect: "var(--violet)", worker: "var(--cyan)", subagent: "var(--sky)" };

  // Labels: role picks always, Pareto points when there is room. Placed greedily so they do
  // not print over each other; a dot without a label still answers to hover.
  // Dots are obstacles too: a label printed over the next point on the Pareto line hid it.
  const placed = all.map((p) => ({ x0: sx(p.x) - 6, x1: sx(p.x) + 6, y0: sy(p.score) - 6, y1: sy(p.score) + 6 }));
  const fits = (box) =>
    box.x0 >= pad.l && box.x1 <= W - pad.r && box.y0 >= pad.t &&
    !placed.some((o) => box.x0 < o.x1 && box.x1 > o.x0 && box.y0 < o.y1 && box.y1 > o.y0);
  const labelFor = (p, text, weight) => {
    const x = sx(p.x);
    const y = sy(p.score);
    const width = text.length * (weight ? 7.4 : 6.6) + 4;
    const tries = [
      { dx: 11, dy: 4, anchor: "start" },
      { dx: -11, dy: 4, anchor: "end" },
      { dx: 0, dy: -12, anchor: "middle" },
      { dx: 0, dy: 20, anchor: "middle" },
    ];
    for (const t of tries) {
      const left = t.anchor === "start" ? x + t.dx : t.anchor === "end" ? x + t.dx - width : x - width / 2;
      const box = { x0: left, x1: left + width, y0: y + t.dy - 12, y1: y + t.dy + 3 };
      if (fits(box)) {
        placed.push({ ...box, label: true });
        return t;
      }
    }
    // A role pick is always named, even over a neighbour's dot: it is the answer the chart is
    // for. Never over another label, though — two picks a hair apart printed on each other.
    if (weight) {
      for (const t of tries) {
        const left = t.anchor === "start" ? x + t.dx : t.anchor === "end" ? x + t.dx - width : x - width / 2;
        const box = { x0: left, x1: left + width, y0: y + t.dy - 12, y1: y + t.dy + 3 };
        const clear =
          box.x0 >= pad.l && box.x1 <= W - pad.r && box.y0 >= pad.t &&
          !placed.some((o) => o.label && box.x0 < o.x1 && box.x1 > o.x0 && box.y0 < o.y1 && box.y1 > o.y0);
        if (clear) {
          placed.push({ ...box, label: true });
          return t;
        }
      }
      return x > W - pad.r - width - 12 ? tries[1] : tries[0];
    }
    return null;
  };
  // Picks claim their label space first.
  const order = [...all].sort((a, b) => (picks[b.id] ? 2 : onFront.has(b.id) ? 1 : 0) - (picks[a.id] ? 2 : onFront.has(a.id) ? 1 : 0));
  const seen = new Set();
  order.forEach((p) => {
    seen.add(p.id);
    const role = p.ghost ? null : picks[p.id];
    const hue = p.ghost ? null : familyHue(p.c.key);
    const selected = state.selected === p.id;
    let g = layer.querySelector(`g.pt[data-id="${CSS.escape(p.id)}"]`);
    const fresh = !g;
    if (fresh) {
      g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      g.setAttribute("class", "pt");
      g.dataset.id = p.id;
      layer.append(g);
    }
    const fill = p.ghost ? "none" : hue || (role ? colour[role] : "var(--dot)");
    const radius = role ? 7 : p.ghost ? 4 : hue ? 6 : 4.5;
    const floor = !p.ghost && state.map === "time" && p.c.speed && p.c.speed.task_minutes_floor_from;
    let label = "";
    if (role) {
      const t = labelFor(p, p.c.label, true);
      if (t) label = `<text x="${t.dx}" y="${t.dy}" text-anchor="${t.anchor}" class="pt-label pick" style="fill:${colour[role]}">${escapeHtml(p.c.label)}</text>`;
    } else if (!p.ghost && (onFront.has(p.id) || hue)) {
      // A chip's dots read by effort alone, the chip giving the model — except a model with one
      // effort, whose lone "High" beside another model's line read as that model's.
      const text = hue && efforts[p.c.key] > 1 ? p.c.effort_label : p.c.label;
      const t = labelFor(p, text, false);
      if (t) label = `<text x="${t.dx}" y="${t.dy}" text-anchor="${t.anchor}" class="pt-label" ${hue ? `style="fill:${hue}"` : ""}>${escapeHtml(text)}</text>`;
    }
    g.innerHTML = `
      <circle r="${radius}" style="fill:${floor ? "none" : fill}${
        floor ? `;stroke:${hue || (role ? colour[role] : "var(--dim)")}` : ""
      }" class="${p.ghost ? "ghost" : role || hue ? "ring" : "dot"}"
        ${floor ? `stroke-width="2" stroke-dasharray="2 2"` : ""}/>
      ${selected ? `<circle r="${radius + 3.5}" fill="none" style="stroke:var(--text)" stroke-width="1.8" pointer-events="none"/>` : ""}
      ${label}
      <circle class="hit" r="11" fill="transparent" ${p.ghost ? "" : `data-id="${escapeHtml(p.id)}" tabindex="0" role="button"`}
        aria-label="${escapeHtml(`${p.c.label}: ${idx(p.score)}, ${map.fmt(p.x)}`)}"/>`;
    g.dataset.x = sx(p.x);
    g.dataset.y = sy(p.score);
    g.dataset.ghost = p.ghost ? "1" : "";
    if (fresh) {
      g.style.transition = "none";
      g.style.transform = `translate(${sx(p.x)}px, ${sy(p.score)}px)`;
      g.getBoundingClientRect(); // commit the start position before transitions resume
      g.style.transition = "";
    } else {
      g.style.transform = `translate(${sx(p.x)}px, ${sy(p.score)}px)`;
    }
  });
  layer.querySelectorAll("g.pt").forEach((g) => {
    if (!seen.has(g.dataset.id)) g.remove();
  });

  parts.length = 0;
  svg.insertAdjacentHTML(
    "beforeend",
    `<g id="crosshair" visibility="hidden" pointer-events="none">
      <line id="cross-x" class="cross"/><line id="cross-y" class="cross"/>
    </g>`
  );
  svg.dataset.padL = pad.l;
  svg.dataset.baseY = H - pad.b;
  const keyMarket = $("#key-market");
  if (keyMarket) keyMarket.hidden = !market.length;
}

/* ---------- map hover: one tooltip, one crosshair ---------- */

function showTip(hit) {
  const svg = $("#scatter");
  const tip = $("#scatter-tip");
  const g = hit.closest("g.pt");
  if (!svg || !tip || !g) return;
  const id = g.dataset.id;
  const candidate = id.startsWith("market|")
    ? (state.view.market || []).find((m) => `market|${m.key}` === id)
    : findCandidate(id);
  if (!candidate) return;
  const cx = Number(g.dataset.x);
  const cy = Number(g.dataset.y);

  const cross = svg.querySelector("#crosshair");
  const lineX = svg.querySelector("#cross-x");
  const lineY = svg.querySelector("#cross-y");
  lineX.setAttribute("x1", cx); lineX.setAttribute("x2", cx);
  lineX.setAttribute("y1", cy); lineX.setAttribute("y2", svg.dataset.baseY);
  lineY.setAttribute("x1", svg.dataset.padL); lineY.setAttribute("x2", cx);
  lineY.setAttribute("y1", cy); lineY.setAttribute("y2", cy);
  cross.setAttribute("visibility", "visible");

  const ghost = Boolean(g.dataset.ghost);
  const minutes = loopMinutes(candidate);
  // Market points carry their lower bound too: a hollow dot is never read as a measured time.
  const floor = timing(candidate).floor;
  const roles = ghost ? [] : rolesPickingNow(candidate);
  const onFrontier = !ghost && frontierIds().has(candidateId(candidate));
  tip.innerHTML = `
    <b>${escapeHtml(candidate.label)}</b>
    <span>${idx(candidate.score)} Intelligence · ${
      candidate.cost_usd ? `${credits(taskCredits(candidate, state.view))} credits a task` : "not priced"
    }</span>
    <span>${
      minutes === null || minutes === undefined
        ? "time per task not measured"
        : floor
        ? `at least ${minutesFigure(candidate)} min a task — untimed, ${escapeHtml(EFFORT_NAMES[floor] || floor)} takes that long`
        : `${timeText(candidate)} a task`
    }${candidate.output_tokens ? ` · ${shortTokens(candidate.output_tokens)} tokens` : ""}</span>
    ${ghost ? `<span class="dim">${escapeHtml(candidate.reason || "not available to us")}</span>` : ""}
    ${roles.length ? `<span class="cyan">today's ${escapeHtml(roles.join(" + "))}</span>` : ""}
    ${!roles.length && onFrontier ? '<span class="cyan">on the cost frontier</span>' : ""}`;
  const rect = svg.getBoundingClientRect();
  const scale = rect.width / 1000;
  const left = cx * scale;
  tip.style.left = `${Math.min(rect.width - 12, Math.max(12, left))}px`;
  tip.style.top = `${cy * scale}px`;
  tip.classList.toggle("flip", left > rect.width * 0.62);
  tip.hidden = false;
}

function hideTip() {
  const tip = $("#scatter-tip");
  const cross = $("#crosshair");
  if (tip) tip.hidden = true;
  if (cross) cross.setAttribute("visibility", "hidden");
}

/* ---------- variant detail: what a clicked dot opens ---------- */

function rolesPickingNow(candidate) {
  const current = plan();
  const out = [];
  Object.entries((current && current.roles) || {}).forEach(([id, slot]) => {
    if (slot.pick && candidateId(slot.pick) === candidateId(candidate)) out.push(id);
  });
  return out;
}

function renderChartDetail() {
  const box = $("#chart-detail");
  if (!box) return;
  const candidate = findCandidate(state.selected);
  if (!candidate) {
    box.hidden = true;
    box.innerHTML = "";
    return;
  }
  const onFrontier = frontierIds().has(candidateId(candidate));
  const dominator = onFrontier ? null : dominatorOf(candidate);
  const roles = rolesPickingNow(candidate);
  const family = state.view.candidates
    .filter((c) => c.key === candidate.key)
    .sort((a, b) => (a.cost_uusd ?? 0) - (b.cost_uusd ?? 0));

  const standing =
    roles.length > 0
      ? `<span class="badge">today's ${roles.join(" + ")}</span>`
      : "";
  const frontierLine = onFrontier
    ? `<span class="badge ok">on the value frontier</span>`
    : dominator
    ? `<span class="badge bad" title="a cheaper variant already scores at least as much">beaten by ${escapeHtml(
        dominator.label
      )}</span>`
    : "";

  box.innerHTML = `
    <div class="detail-head">
      <div>
        <div class="eyebrow">Variant</div>
        <h3>${escapeHtml(candidate.label)}</h3>
        ${eddaLink(candidate.key)}
      </div>
      <button class="toggle" id="detail-close" aria-label="Close">×</button>
    </div>
    <div class="badges">
      <span class="badge">${idx(candidate.score)} Intelligence</span>
      <span class="badge">${
        candidate.priced ? `${credits(taskCredits(candidate, state.view))} credits / task` : "not priced yet"
      }</span>
      <span class="badge" ${
        timing(candidate).floor
          ? `title="Not timed — ${escapeHtml(EFFORT_NAMES[timing(candidate).floor] || timing(candidate).floor)} already takes this long: a lower bound"`
          : ""
      }>${
        loopMinutes(candidate) === null || loopMinutes(candidate) === undefined
          ? "time not measured"
          : `${timeText(candidate)} a task${timing(candidate).floor ? " · lower bound" : ""}`
      }</span>
      ${candidate.output_tokens ? `<span class="badge">${num(candidate.output_tokens)} tokens out</span>` : ""}
      ${copilotBadge(candidate.copilot)}
      ${frontierLine}
      ${standing}
    </div>
    ${
      dominator && !onFrontier
        ? `<p class="why">A cheaper variant (${escapeHtml(
            dominator.label
          )}) reaches ${idx(dominator.score)} for ${usd(dominator.cost_usd)} — this one only makes
           sense when you specifically want more than that and accept paying for it.</p>`
        : ""
    }
    ${
      family.length > 1
        ? `<div class="family">
             <div class="eyebrow">Every ${escapeHtml(
               candidate.label.split(" · ")[0]
             )} effort level, cheapest first</div>
             ${family
               .map((variant) => {
                 const id = candidateId(variant);
                 const here = id === candidateId(candidate);
                 const vFrontier = frontierIds().has(id);
                 return `<button class="family-row ${here ? "here" : ""}" data-id="${escapeHtml(id)}">
                   <span class="headline">${escapeHtml(variant.effort_label)}${vFrontier ? ' <i class="fmark cyan">frontier</i>' : ""}</span>
                   <span class="mono">${idx(variant.score)} · ${
                     variant.priced ? `${credits(taskCredits(variant, state.view))} cr` : "unpriced"
                   } · ${timeText(variant)}</span>
                 </button>`;
               })
               .join("")}
           </div>`
        : ""
    }`;
  box.hidden = false;

  $("#detail-close").addEventListener("click", () => selectVariant(null));
  box.querySelectorAll(".family-row").forEach((row) => {
    row.addEventListener("click", () => toggleVariant(row.getAttribute("data-id")));
  });
}

/* ---------- value ladder ---------- */

function renderLadder(view) {
  const box = $("#ladder");
  box.innerHTML = "";
  /* The frontier only: every variant, frontier or not, is in All models. */
  view.ladder.forEach((rung) => {
    const id = `${rung.key}|${rung.effort}`;
    const cls = ["rung", rung.verdict || "fair", state.selected === id ? "here" : ""]
      .filter(Boolean)
      .join(" ");
    /* The cheapest frontier rung has no step before it, so it introduces the ladder instead. */
    if (!rung.verdict) {
      box.append(
        tag(`<button class="${cls}" data-id="${escapeHtml(id)}">
          <div><span class="headline">${escapeHtml(rung.label)}</span>
            <div class="step">starting point — as cheap as it gets</div></div>
          <div class="price">${idx(rung.score)} · ${usd(rung.cost_usd)}</div>
        </button>`)
      );
      return;
    }
    const message =
      rung.verdict === "bargain"
        ? "pennies for a real jump in quality"
        : rung.verdict === "steep"
        ? "expensive for very little — only when it truly matters"
        : "a fair trade";
    box.append(
      tag(`<button class="${cls}" data-id="${escapeHtml(id)}">
        <div><span class="headline">${escapeHtml(rung.label)}</span>
          <div class="step">from ${escapeHtml(rung.from_label)}: +${rung.delta_score_pp} pts for +${usd(rung.delta_cost_usd)} → <b>${usd(rung.usd_per_pp)} a point</b> — ${message}</div></div>
        <div class="price">${idx(rung.score)} · ${usd(rung.cost_usd)}</div>
      </button>`)
    );
  });

  box.querySelectorAll(".rung").forEach((rung) => {
    // The ladder folds out under the chart; a rung opens its variant on the cost chart above.
    rung.addEventListener("click", () => {
      if (state.map !== "cost") {
        state.map = "cost";
        store("kvasir.map", state.map);
        hideTip();
        renderMapTabs();
      }
      selectVariant(rung.getAttribute("data-id"));
      $("#scatter").scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "center" });
    });
  });
}

/* ---------- sortable tables ----------

   Two of the three tables on this page are data you scan (drift, all models); the budget
   breakdown carries an order that means something (architect, worker, subagent) and sorting it
   would destroy the point. So this is opt-in.

   Cells carry `data-sort` with the raw value, because the rendered text is formatted for
   reading — "$0.075", "59–88", "+3.8" — and sorting the formatting gives nonsense. An empty
   `data-sort` means "no value": those rows sink to the bottom in both directions, so
   ascending by score never opens with a wall of models nobody benchmarked. */

const SORT_STATE = {};

function sortValue(cell) {
  const raw = cell.dataset.sort;
  if (raw === undefined) return cell.textContent.trim().toLowerCase();
  if (raw === "") return null;
  const num = Number(raw);
  return Number.isNaN(num) ? raw.toLowerCase() : num;
}

function applySort(tableId) {
  const table = document.getElementById(tableId);
  const state = SORT_STATE[tableId];
  if (!table || !state || !table.tBodies[0]) return;
  const body = table.tBodies[0];
  [...body.rows]
    .sort((a, b) => {
      const left = sortValue(a.cells[state.index]);
      const right = sortValue(b.cells[state.index]);
      if (left === null || right === null) return left === right ? 0 : left === null ? 1 : -1;
      if (left === right) return 0;
      return (left > right ? 1 : -1) * state.dir;
    })
    .forEach((row) => body.append(row));
  [...table.tHead.rows[0].cells].forEach((th, index) => {
    if (th.dataset.nosort !== undefined) return;
    th.setAttribute(
      "aria-sort",
      index === state.index ? (state.dir === 1 ? "ascending" : "descending") : "none"
    );
  });
}

function makeSortable(tableId, fallback) {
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
        const dir =
          current && current.index === index ? -current.dir : th.classList.contains("num") ? -1 : 1;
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

/* Which role, if any, this model fills at the selected tier — the line back from a table of
   numbers to the decision the page exists to make. */
function roleChips(key, effort) {
  const current = plan();
  if (!current || !current.roles) return "";
  return Object.entries(current.roles)
    .filter(
      ([, slot]) =>
        slot.pick && slot.pick.key === key && (effort === undefined || slot.pick.effort === effort)
    )
    .map(([role]) => {
      const tier = (state.view.tiers || []).find((t) => t.id === role);
      return tier
        ? `<span class="tier-chip ${tier.accent}" style="margin-left:.4rem">${escapeHtml(tier.name)}</span>`
        : "";
    })
    .join("");
}

/* ---------- drift ---------- */

function sparkline(points, delta) {
  if (!points || points.length < 2) return '<span class="dim mono" style="font-size:.75rem">no history yet</span>';
  const values = points.map((p) => p[1]);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const W = 132;
  const H = 30;
  const sx = (i) => (i / (points.length - 1)) * W;
  const sy = (value) => H - 3 - ((value - min) / span) * (H - 6);
  const raw = values.map((value, i) => `${sx(i).toFixed(1)},${sy(value).toFixed(1)}`).join(" ");
  const window = 5;
  const smooth = values
    .map((_, i) => {
      const slice = values.slice(Math.max(0, i - window + 1), i + 1);
      return slice.reduce((a, b) => a + b, 0) / slice.length;
    })
    .map((value, i) => `${sx(i).toFixed(1)},${sy(value).toFixed(1)}`)
    .join(" ");
  const colour = delta === null || delta === undefined ? "var(--dim)" : delta < 0 ? "var(--violet)" : "var(--cyan)";
  return `<svg viewBox="0 0 ${W} ${H}" style="width:132px;height:30px">
    <polyline points="${raw}" fill="none" style="stroke:var(--dot)" stroke-width="1"/>
    <polyline points="${smooth}" fill="none" style="stroke:${colour}" stroke-width="2"/>
  </svg>`;
}

function renderDrift(drift, history, source) {
  // The score column and the sparklines come from different endpoints of the same site, and
  // since September they fail apart: scores went key-only, the run history stayed open. If
  // half the section is frozen, the section has to say which half.
  const stale = $("#drift-stale");
  const archive = source && source.retired ? source : null;
  const live = Boolean(state.view && state.view.drift_live);
  if (stale) stale.classList.toggle("archived", !live);
  const region = $("#drift-region");
  if (region) region.hidden = !drift.length;
  if (stale && !live) {
    // Policy from the flag, availability from the snapshot: a fresh database has no archived
    // reading, and the veto is off either way.
    stale.hidden = false;
    if (archive) {
      const taken = (archive.captured_at || "").slice(0, 16).replace("T", " ");
      const last = history && history.last_point ? dayMonth(history.last_point) : null;
      stale.textContent =
        `AI Stupid Level is retired. Its data API became paid-only on ${archive.retired_on}, so Kvasir ` +
        `stopped reading it. The scores below are its last reading, taken ${taken} UTC` +
        (last ? `; the sparklines, Δ7d and min–max cover the seven days up to ${last}` : "") +
        ". The drift veto is off: no drift score moves a pick, and the verdict is decided on " +
        "score, cost and time alone.";
    } else {
      stale.textContent =
        "AI Stupid Level is retired, and this archive holds no reading of it. The drift veto is " +
        "off: no drift score moves a pick.";
    }
  } else if (stale) {
    // Two separate conditions: the source failing its last poll, and the data being old
    // enough to stop deciding anything. Either is worth a banner; neither is worth one
    // once the source has recovered and the numbers are current again.
    const failing = source && (source.failing || source.last_error);
    const untrusted = state.view && state.view.drift_trusted === false;
    const error = failing ? source.last_error : null;
    stale.hidden = !(failing || untrusted);
    if (failing || untrusted) {
      const why = !error
        ? "the last reading is older than the drift check trusts"
        : /api key|401|403/i.test(error)
        ? "the scores endpoint now requires an API key"
        : "the scores endpoint is failing";
      const suspended = untrusted
        ? " The drift veto is suspended while the scores are this old, so the verdict above is " +
          "decided on cost and score alone."
        : "";
      stale.textContent =
        `Scores frozen at ${((source && source.captured_at) || "").slice(0, 16).replace("T", " ") || "no reading"} — ${why}. ` +
        "The sparklines, Δ7d and min–max below come from the run history, which is still current." +
        suspended;
    }
  }
  const note = $("#drift-refreshed");
  if (note && (archive || !live)) {
    note.textContent = "";
  } else if (note) {
    const every =
      history && history.interval_minutes
        ? `every ${Math.round(history.interval_minutes / 60)} h`
        : "";
    note.textContent =
      history && history.last_run
        ? ` Run history pulled ${ago(history.last_run)}, ${every}.`
        : " Run history has not been pulled yet.";
  }
  const body = $("#drift tbody");
  body.innerHTML = "";

  // A model can look excellent here and still be unusable at work. Saying so in the row
  // stops the table from arguing for a model the verdict is not allowed to pick.
  const view = state.view || {};
  const offBoard = new Map((view.excluded || []).map((c) => [c.key, c.unavailable_reason]));
  // Anything Copilot sells, benchmarked or not. A drift row in neither list is a model this
  // page cannot put to work at all — retired from Copilot, or never carried.
  const sold = new Set([
    ...(view.candidates || []).map((c) => c.key),
    ...(view.excluded || []).filter((c) => c.copilot).map((c) => c.key),
    ...(view.copilot_only || []).map((c) => c.key),
  ]);

  drift.forEach((row) => {
    const arrow = row.trend === "up" ? "↑ rising" : row.trend === "down" ? "↓ falling" : "→ steady";
    const trendRank = row.trend === "up" ? 1 : row.trend === "down" ? -1 : 0;
    const cls = row.trend === "down" ? "violet" : row.trend === "up" ? "cyan" : "dim";
    const delta =
      row.delta_7d === null || row.delta_7d === undefined
        ? "—"
        : `${row.delta_7d > 0 ? "+" : ""}${row.delta_7d}`;
    const deltaCls = row.delta_7d < 0 ? "violet" : row.delta_7d > 0 ? "cyan" : "dim";
    const spread =
      row.min_7d === null || row.min_7d === undefined || row.max_7d === null || row.max_7d === undefined
        ? ""
        : row.max_7d - row.min_7d;
    const reason = offBoard.get(row.key) || (sold.has(row.key) ? null : "not in Copilot");
    if (reason && !state.showAll) return;
    const marks = [
      row.stale ? "· not refreshed" : "",
      reason ? `· ${reason}` : "",
    ]
      .filter(Boolean)
      .join(" ");
    body.append(
      tag(`<tr>
        <td data-sort="${escapeHtml(row.label)}">${escapeHtml(row.label)}${roleChips(row.key)}
          ${marks ? `<span class="dim mono" style="font-size:.68rem"> ${escapeHtml(marks)}</span>` : ""}</td>
        <td class="num" data-sort="${row.score ?? ""}"><b>${row.score === null ? "—" : Math.round(row.score)}</b></td>
        <td data-nosort>${sparkline(row.points, row.delta_7d)}</td>
        <td class="num ${deltaCls}" data-sort="${row.delta_7d ?? ""}">${delta}</td>
        <td class="num dim" data-sort="${spread}">${row.min_7d ?? "—"}–${row.max_7d ?? "—"}</td>
        <td class="${cls} mono" style="font-size:.78rem" data-sort="${trendRank}">${arrow}</td>
      </tr>`)
    );
  });
  makeSortable("drift", { index: 1, dir: -1 });
}

/* ---------- all models: score, price and time in one table ----------

   This used to be two tables — "how it feels" and "Copilot prices" — that repeated each
   other's columns. One row per variant now, because the interesting fact lives between
   efforts of one model rather than between models. The time filter uses the same ceilings as
   the patience switch, so the two speak one vocabulary. */

function timeFilters() {
  return [null, ...clockTicks()];
}

function renderWaitFilter() {
  const box = $("#wait-filter");
  if (!box) return;
  box.innerHTML = timeFilters()
    .map(
      (limit) =>
        `<button class="toggle" data-limit="${limit ?? ""}" aria-pressed="${state.waitFilter === limit}">${
          limit === null ? "Any time" : `≤ ${limit} min`
        }</button>`
    )
    .join("");
  box.querySelectorAll("button").forEach((button) => {
    button.addEventListener("click", () => {
      const raw = button.getAttribute("data-limit");
      state.waitFilter = raw === "" ? null : Number(raw);
      renderWaitFilter();
      renderModels(state.view);
    });
  });
}

const agentic = (c) =>
  c && c.automation_bench !== null && c.automation_bench !== undefined &&
  c.terminal_bench !== null && c.terminal_bench !== undefined
    ? Math.round(((c.automation_bench + c.terminal_bench) / 2) * 10) / 10
    : null;

function renderModels(view) {
  const body = $("#models tbody");
  if (!body) return;
  body.innerHTML = "";

  // Everything GitHub sells us belongs here, including the models the organisation has
  // switched off — their numbers are facts, and their absence from the verdict is a choice
  // worth showing next to them.
  // The models switched off for us, and the ones nobody has scored, are listed only when the
  // switch above the verdict opens the full board: by default the table is what you can start.
  const rows = [...view.candidates, ...(state.showAll ? view.excluded || [] : [])].filter((candidate) => {
    if (state.waitFilter === null) return true;
    // Seconds, as the patience rule compares them: 182 s is not within 3 minutes.
    const seconds = timing(candidate).seconds;
    return seconds !== null && seconds <= state.waitFilter * 60;
  });

  rows.forEach((candidate) => {
    const label = escapeHtml(candidate.label);
    const availability = candidate.available === false ? "off" : "";
    const focus = candidate.key === requestedKey ? " row-focus" : "";
    const minutes = loopMinutes(candidate);
    const floor = candidate.speed && candidate.speed.task_minutes_floor_from;
    const first = firstAnswer(candidate);
    const cr = taskCredits(candidate, view);
    const speed = candidate.speed || {};
    const copilot = candidate.copilot;
    // A loop under two minutes keeps you in the flow; past six you have gone to do something else.
    const feel = !minutes ? "" : minutes < 2 ? "stay in the flow" : minutes <= 6 ? "a coffee" : "come back later";
    const marks = [
      candidate.available === false ? candidate.unavailable_reason : "",
      candidate.deprecated ? "retired by its vendor" : "",
    ].filter(Boolean);
    body.append(
      tag(`<tr class="${availability}${focus}">
        <td data-sort="${label}">${label}${eddaLink(candidate.key, "Card")}${roleChips(candidate.key, candidate.effort)}${
          marks.length
            ? `<span class="dim" style="font-size:.75rem"> · ${escapeHtml(marks.join(" · "))}</span>`
            : ""
        }</td>
        <td class="num" data-sort="${candidate.score ?? ""}">${idx(candidate.score)}</td>
        <td class="num dim" data-sort="${agentic(candidate) ?? ""}">${idx(agentic(candidate))}</td>
        <td class="num dim" data-sort="${candidate.frontiercode ?? ""}">${idx(candidate.frontiercode)}</td>
        <td class="num" data-sort="${cr ?? ""}">${
          cr === null ? '<span class="dim" title="Artificial Analysis has not priced it">not priced</span>' : credits(cr)
        }</td>
        <td class="num" data-sort="${minutes ?? ""}" ${
          floor ? `title="Not timed — ${escapeHtml(EFFORT_NAMES[floor] || floor)} already takes this long"` : ""
        }>${timeText(candidate)}</td>
        <td class="wait-cell" data-nosort>${
          minutes
            ? `${bar(clockX(minutes), "violet-fill")}<span class="dim feel">${feel}</span>`
            : '<span class="dim feel">not timed</span>'
        }</td>
        <td class="num dim" data-sort="${first ?? ""}">${secs(first)}</td>
        <td class="num" data-sort="${speed.tokens_per_second ?? ""}">${
          speed.tokens_per_second ? Math.round(speed.tokens_per_second) : "—"
        }</td>
        <td class="num" data-sort="${copilot ? copilot.output_usd : ""}">${
          copilot ? `$${copilot.input_usd} / $${copilot.output_usd}` : "—"
        }</td>
      </tr>`)
    );
  });

  // Sold by GitHub, but nobody has scored it at a named effort: its price is a fact, its
  // quality is not known. Only shown while no time filter is on — it has no time to filter.
  if (state.waitFilter === null && state.showAll) {
    (view.copilot_only || []).forEach((model) => {
      body.append(
        tag(`<tr class="off${model.key === requestedKey ? " row-focus" : ""}">
          <td data-sort="${escapeHtml(model.label)}">${escapeHtml(model.label)}${eddaLink(model.key, "Card")}
            <span class="dim" style="font-size:.75rem"> · not scored at a named effort</span></td>
          <td class="num" data-sort="">—</td><td class="num" data-sort="">—</td><td class="num" data-sort="">—</td>
          <td class="num" data-sort="">—</td><td class="num" data-sort="">—</td><td></td>
          <td class="num" data-sort="">—</td><td class="num" data-sort="">—</td>
          <td class="num" data-sort="${model.output_usd ?? ""}">$${model.input_usd} / $${model.output_usd}</td>
        </tr>`)
      );
    });
  }

  const note = $("#models-note");
  if (note) {
    const timed = rows.filter((c) => loopMinutes(c) !== null && loopMinutes(c) !== undefined).length;
    note.textContent =
      `${rows.length} variants${state.waitFilter === null ? "" : ` finish a task within ${state.waitFilter} min`}; ` +
      `${timed} of them with a measured time per task. Every number comes from Artificial Analysis, run ` +
      `on their own hardware, except the Copilot price. Time per task is decode time with reasoning included; "≥" marks an effort nobody ` +
      `timed, shown at the time its slower-thinking sibling below already takes. A model with no time ` +
      `at all is not slow — nobody has timed it. Agentic is the mean of AutomationBench and ` +
      `${terminalBenchLabel(view)} — what the subagent is chosen on. ${frontierCodeLabel(view)} ` +
      `(changes a maintainer would merge) is shown for context; no pick is made from it.` +
      (state.showAll ? "" : " Models switched off for us, or never scored, appear with the full board.");
  }
  $("#models-agentic").title = `Mean of AutomationBench and ${terminalBenchLabel(view)} — what the subagent is chosen on`;
  $("#models-frontiercode").title = `${frontierCodeLabel(view)}: changes a maintainer would merge — coding context only, no pick is made from it`;
  makeSortable("models", { index: 1, dir: -1 });
  renderCodingAlternative(view);
}

/* EXP-01 option D: coding context for the selected worker, read from the server's comparison.
   A variant inside the worker's own bounds (enabled, sold, priced, share, patience, under the
   architect) that scores higher on FrontierCode-AA at no higher cost per task. It is shown, never
   picked: the roles stay on the Intelligence Index and the agentic score. */
function renderCodingAlternative(view) {
  const box = $("#coding-alt");
  if (!box) return;
  const current = plan();
  const slot = current && current.roles && current.roles.worker;
  const alt = slot && slot.pick ? slot.coding_alternative : null;
  box.hidden = !alt;
  if (!alt) return;
  const label = escapeHtml(alt.version || frontierCodeLabel(view));
  const side = (c) =>
    `<b>${escapeHtml(c.label)}</b> — ${idx(c.frontiercode)}, ${credits(c.per_task_credits)} credits and ` +
    `${escapeHtml(timeText(c))} a task`;
  const lead = `<span class="eyebrow">Coding alternative · today's worker</span> `;
  if (alt.status === "found") {
    const quicker =
      alt.faster === true
        ? " It is also quicker per task, both times measured."
        : alt.faster === null
        ? " One of the two times is a lower bound, so nothing is said about which is quicker."
        : "";
    box.innerHTML =
      lead +
      `On ${label}, ${side(alt.alternative)} against the worker's ${side(alt.pick)}. ` +
      "Same bounds as the worker: enabled for us, sold and priced, inside its share and patience, at or " +
      `under the architect.${quicker} <span class="dim">Context only — it changes no pick; the worker is chosen on the Intelligence Index.</span>`;
  } else if (alt.status === "none") {
    box.innerHTML =
      lead +
      `Nothing within the worker's bounds scores higher on ${label} than ${side(alt.pick)}, for no more ` +
      "credits a task.";
  } else if (alt.status === "unscored") {
    box.innerHTML = lead + `${escapeHtml(slot.pick.label)} has no ${label} score at this effort, so no coding comparison is made.`;
  } else {
    box.innerHTML = lead + "This reading does not say which FrontierCode version it scored, so no coding comparison is made.";
  }
}

/* ---------- coding agents ----------

   A row is a harness + model + effort. By default: for each variant we can start, its best
   harness, plus every Copilot CLI row of a model we can start; the switch above the verdict
   opens every row that names one model at one effort. Rows that name no single model at one
   effort are listed by name only. */

const AGENT_COMPONENTS = ["frontiercode", "terminal_bench", "swe_atlas_qna"];
const COMPONENT_HEADS = {
  frontiercode: ["FrontierCode", "changes a maintainer would merge"],
  terminal_bench: ["Terminal", "agentic coding in a terminal, run inside the harness"],
  swe_atlas_qna: ["Repo Q&A", "questions about a repository"],
};

/* The three component columns follow the reading: their names and versions come from the
   snapshot (`components`), in the page's fixed order. An older snapshot without them keeps the
   static headers. The <th> elements stay, so the sort handlers bound to them survive. */
function renderComponentHeads(components) {
  const heads = [...document.querySelectorAll("#agents th[data-component]")];
  const byKey = Object.fromEntries((components || []).map((c) => [c.key, c]));
  const keys = [
    ...AGENT_COMPONENTS.filter((key) => byKey[key]),
    ...Object.keys(byKey).filter((key) => !AGENT_COMPONENTS.includes(key)),
  ];
  if (keys.length !== heads.length) return AGENT_COMPONENTS;
  keys.forEach((key, i) => {
    const [short, what] = COMPONENT_HEADS[key] || [byKey[key].name || key, ""];
    heads[i].textContent = short;
    heads[i].title = `${byKey[key].name || short}${what ? `: ${what}` : ""}`;
  });
  return keys;
}
const percent = (value) =>
  value === null || value === undefined ? "—" : `${Math.round(value * 100)}%`;

function harnessChip(row) {
  return row.copilot_harness
    ? `<span class="tier-chip cyan" title="Made by GitHub: this exact setup runs in Copilot">${escapeHtml(row.harness_label)}</span>`
    : `<span class="tier-chip dim" title="Context: Copilot does not run this harness">${escapeHtml(row.harness_label)}</span>`;
}

function renderAgents(view) {
  const agents = view.coding_agents;
  const body = $("#agents tbody");
  if (!body) return;
  body.innerHTML = "";
  const source = (view.sources || {})["aa-agents"] || {};
  const version = agents && agents.benchmark_version ? ` v${agents.benchmark_version}` : "";
  $("#agents-eyebrow").textContent =
    `Artificial Analysis · Coding Agent Index${version}` +
    (agents && agents.as_of ? ` · data of ${dayMonth(agents.as_of)}` : "");

  const top = $("#agents-top");
  if (!agents) {
    top.textContent = source.last_error
      ? `Not read yet: ${source.last_error}`
      : "Not read yet — the first reading arrives with the next collection round.";
    ["#agents-version-note", "#agents-harness", "#agents-unidentified"].forEach((sel) => ($(sel).hidden = true));
    $("#agents-caption").textContent = "";
    return;
  }

  const best = agents.top;
  const fallback = (r) =>
    r.fallback_rate === null || r.fallback_rate === undefined ? "" : ` · fallback ${percent(r.fallback_rate)}`;
  top.innerHTML = best
    ? `<b>Highest measured run for an enabled model:</b> ${escapeHtml(best.label.split(" · ")[0])} · ${escapeHtml(
        best.effort_label
      )} in ${escapeHtml(best.harness_label)} — <b>${idx(best.score)}</b> on the index · ` +
      `<b>${credits(best.per_run_credits)}</b> credits · <b>${escapeHtml(minutesText(best.wall_minutes))}</b> a run` +
      `${fallback(best)}.` +
      (best.copilot_harness
        ? ""
        : ` <span class="dim">The model is in Copilot; ${escapeHtml(best.harness_label)} is its maker's harness, not Copilot's.</span>`)
    : agents.availability_known === false
    ? "Waiting for GitHub Copilot's model list: until it is read, no run is named as one we can start."
    : "No model we can start has a row on the Coding Agent Index.";
  renderBifrostLink(best);

  // Six weeks after a version change, as for the Intelligence Index: scores either side of the
  // date are not the same measurement.
  const note = $("#agents-version-note");
  const history = agents.version_history || [];
  note.hidden = true;
  if (history.length >= 2) {
    const current = history[history.length - 1];
    const previous = history[history.length - 2];
    const since = new Date(current.first_seen);
    if ((Date.now() - since.getTime()) / 86400000 <= 45) {
      note.hidden = false;
      note.textContent =
        `Coding Agent Index v${current.version} replaced v${previous.version} on ${dayMonth(current.first_seen)} — ` +
        "scores either side of that date are not the same measurement.";
    }
  }

  const spread = agents.harness_spread;
  const harness = $("#agents-harness");
  harness.hidden = !spread;
  if (spread) {
    const place = (n) => `${n}${n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd" : n % 10 === 3 && n !== 13 ? "rd" : "th"}`;
    harness.innerHTML =
      `Harness matters: <b>${escapeHtml(spread.label)}</b> scores ${idx(spread.min)}–${idx(spread.max)} across ` +
      `${spread.harnesses} harnesses at the same effort; <b>${escapeHtml(spread.copilot_label)}</b> is ` +
      `${place(spread.copilot_rank)} at ${idx(spread.copilot_score)}. Only the ${escapeHtml(spread.copilot_label)} ` +
      "rows are a setup you can run as it is; the others show what the model does in its maker's harness.";
  }

  const componentKeys = renderComponentHeads(agents.components);
  agents.rows.forEach((row) => {
    const off = row.available === false;
    const components = componentKeys.map((key) => (row.components || {})[key]);
    body.append(
      tag(`<tr class="${off ? "off" : ""}">
        <td class="pick-cell" data-sort="${escapeHtml(row.label)}">${escapeHtml(row.label.split(" · ")[0])}<em>${escapeHtml(
          row.effort_label
        )}</em>${roleChips(row.key, row.effort)}${
          off ? `<span class="dim reason"> · ${escapeHtml(row.unavailable_reason)}</span>` : ""
        }</td>
        <td data-sort="${escapeHtml(row.harness_label)}">${harnessChip(row)}</td>
        <td class="num" data-sort="${row.score ?? ""}"><b>${idx(row.score)}</b></td>
        ${components.map((v) => `<td class="num dim" data-sort="${v ?? ""}">${idx(v)}</td>`).join("")}
        <td class="num" data-sort="${row.per_run_credits ?? ""}" ${
          row.cost_usd === null ? "" : `title="${escapeHtml(usd(row.cost_usd))} a run"`
        }>${row.per_run_credits === null ? '<span class="dim">not priced</span>' : credits(row.per_run_credits)}</td>
        <td class="num" data-sort="${row.wall_minutes ?? ""}">${escapeHtml(minutesText(row.wall_minutes))}</td>
        <td class="num dim" data-sort="${row.steps ?? ""}">${num(row.steps)}</td>
        <td class="num dim" data-sort="${row.fallback_rate ?? ""}">${percent(row.fallback_rate)}</td>
      </tr>`)
    );
  });

  $("#agents-caption").textContent = state.showAll
    ? `${agents.rows.length} rows that name one model at one effort; models we cannot start are dimmed.`
    : `${agents.rows.length} rows: for each model and effort we can start, its best harness, and every ` +
      `Copilot CLI row (${agents.named_count} with the full board).`;

  const unnamed = $("#agents-unidentified");
  unnamed.hidden = !agents.unidentified.length;
  unnamed.textContent =
    "Not shown, because the source names no single model at one effort: " +
    `${agents.unidentified.join(", ")}. Archived all the same.`;
  makeSortable("agents", { index: 2, dir: -1 });
}

/* Bifrost compares the control planes themselves — policy, authentication, what an organisation
   can switch on. The link is built by the server from a small checked mapping; the page only
   accepts it on Bifrost's own HTTPS origin and comparator path, and writes it as text. */
const BIFROST_ORIGIN = "https://bifrost.blinkneuron.eu";
const BIFROST_PATH = "/harnesses/";

function bifrostHref(url) {
  try {
    const parsed = new URL(url);
    return parsed.origin === BIFROST_ORIGIN && parsed.pathname === BIFROST_PATH ? parsed.href : null;
  } catch {
    return null;
  }
}

function renderBifrostLink(best) {
  const line = $("#agents-compare");
  if (!line) return;
  const href = best ? bifrostHref(best.compare_url) : null;
  line.hidden = !href;
  line.textContent = "";
  if (!href) return;
  const pair = href.includes("&cmp=");
  const link = document.createElement("a");
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = pair
    ? `Compare ${best.harness_label} with Copilot CLI in Bifrost ↗`
    : "Compare Copilot CLI with other harnesses in Bifrost ↗";
  line.append(
    link,
    document.createTextNode(
      " Organisation mode: what each harness lets an organisation control, beside the run above."
    )
  );
}

/* LiveNerf: one independent drift series for one model, as one attributed line. A note beside
   the archived drift table — it vetoes nothing. */
function renderLiveNerf(view) {
  const note = $("#livenerf-note");
  if (!note) return;
  const live = view.livenerf;
  note.hidden = !live;
  if (!live) return;
  const latest = live.latest;
  const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "±");
  const delta =
    latest.delta_pp === null
      ? "no delta published"
      : `Δ ${sign(latest.delta_pp)}${Math.abs(latest.delta_pp).toFixed(1)} ± ${latest.delta_se_pp.toFixed(1)} points`;
  const span = `days ${latest.days[0]}–${latest.days[1]}, ${dayMonth(latest.starts)}–${dayMonth(latest.ends)}`;
  const verdict = live.changes.length
    ? `${escapeHtml(live.changes[live.changes.length - 1].decision)} in window ${
        live.changes[live.changes.length - 1].window
      }; ${live.no_change} of ${live.windows} windows since launch week show no change`
    : `no change in ${live.windows} windows since launch week`;
  note.innerHTML =
    `<b>${escapeHtml(live.label)} through Claude Code</b> (<a href="${escapeHtml(live.url)}" target="_blank" rel="noopener">LiveNerf</a>, ` +
    `${escapeHtml(live.license)}): ${verdict}; latest window ${escapeHtml(span)}: ${escapeHtml(delta)} against launch week. ` +
    `<span class="dim">It measures knowledge and reasoning questions (GPQA, MMLU-Pro, competition math), not coding, ` +
    "through a Claude Max subscription, not Copilot; its table publishes no effort. A note only: it changes no pick.</span>";
}

/* ---------- footer ---------- */

function renderMethod(view) {
  const method = $("#method");
  const thresholds = view.thresholds;
  const assumptions = view.assumptions;
  const disabled = (view.disabled_by_config || []).join(", ");
  const levels = (view.patience || [])
    .map((p) =>
      p.worker === null ? `${p.label} (no limit)` : `${p.label} (${ceilingText(p.worker)})`
    )
    .join(", ");
  method.innerHTML = `
    <div>Quality, cost and time come from Artificial Analysis — Intelligence Index
      v${escapeHtml(view.benchmark_version || "?")}, the cost of one index task, and the time one task
      takes — always for the effort level named on the card, and all from the same runs.
      ${
        view.drift_live
          ? `Drift comes from AI Stupid Level and acts as a veto rather than another number in an average: a
      model on the way down loses to a comparable model that is holding steady.`
          : `Drift came from AI Stupid Level and acted as a veto: a model on the way down lost to a
      comparable model that held steady. The veto is off — no drift score moves a pick.${
        driftArchive()
          ? ` AI Stupid Level stopped on ${escapeHtml(driftArchive().retired_on)}, when
      ${escapeHtml(driftArchive().retired_reason)}; Archived drift, below, keeps its last reading with its date.`
          : " This archive holds no reading of it."
      }`
      }</div>
    <div>Three roles. The architect and the worker are sized on a small base day inside the tier,
      split ${Math.round(assumptions.budget_shares.architect * 100)}/${Math.round(assumptions.budget_shares.worker * 100)}:
      the architect takes the best model its share affords, the worker climbs the value ladder while
      a point costs at most $${thresholds.fair_usd_per_pp.toFixed(2)}, and never scores or costs more
      than the architect. For mechanical work the worker's card names a quicker effort of the same
      model — one that takes half the time or less. The rest of the tier's daily credits is shown as
      throughput: more runs, not dearer models.</div>
    <div>The subagent is what the architect hands a sub-task to and does not watch. It is chosen on
      Artificial Analysis's agentic evaluations rather than the Intelligence Index: AutomationBench
      (multi-step work across tools and APIs) and ${escapeHtml(terminalBenchLabel(view))} (agentic coding in a terminal),
      averaged. It starts at the cheapest model that reaches
      ${Math.round(assumptions.subagent_bar * 100)}% of the agentic leader and climbs while an agentic
      point costs at most $${thresholds.fair_usd_per_pp.toFixed(2)}. Both evaluations run in
      Artificial Analysis's own agent harness, and cost and time per task still come from the
      Intelligence Index runs.</div>
    <div>${escapeHtml(frontierCodeLabel(view))} — Artificial Analysis's coding evaluation of changes a
      maintainer would merge — is shown on every card and in the Models table as coding context, at
      the same effort as the other numbers. No role is chosen on it, and it changes no pick; "not
      run" means the variant has no score at that effort.</div>
    <div>Patience sets the longest the worker and the subagent may take over one task — Artificial
      Analysis's time per index task, reasoning included: ${escapeHtml(levels)}. They are the loops,
      so one slow loop makes the whole session slow; the architect plans once and is never on this
      clock. A variant nobody has timed cannot take a loop role while a limit is set — nothing says
      it keeps to it — and the card names it; at Any pace it competes. An untimed effort is held to
      the time of a lower effort of the same model when that one was timed.</div>
    <div>The board is limited to models we can actually start: a model has to appear on GitHub's
      Copilot pricing page, and not be one this organisation has switched off
      (${escapeHtml(disabled || "none")}). A model Artificial Analysis has scored but not yet priced is
      shown but never planned. Anything else is collected and archived, but never recommended — the
      switch above the verdict opens the full board so the cost of that restriction stays visible.</div>
    <div>Coding agents: Artificial Analysis's Coding Agent Index runs a model inside a real coding
      agent — Codex, Claude Code, Antigravity CLI, Copilot CLI and others — on three agentic
      evaluations, and publishes one row per harness, model and effort. Each card names its pick's
      run, or the nearest effort of the same model that was run, with its harness; nothing is
      estimated, and no pick is made from it. Its minutes are the wall time of a whole run, a longer
      clock than the loop patience is set on. Claude Code rows ran with its default fallback: a share
      of attempts refused for safety was finished by another model, shown as Fallback.</div>
    <div>Credits: 1 AI credit = $${view.credit_usd.toFixed(2)}, ${
      view.credit_usd_verified ? "read today from" : "assumed — not readable today in"
    } GitHub's pricing page${
      view.credit_usd_quote ? `: <i class="dim">“${escapeHtml(view.credit_usd_quote)}”</i>` : ""
    }</div>`;

  const archive = view.archive;
  $("#archive").innerHTML = `<p class="mono" style="font-size:.75rem;letter-spacing:.1em">
      ARCHIVE: ${archive.snapshots} SNAPSHOTS · ${num(archive.observations)} READINGS · SINCE ${escapeHtml(
    (archive.since || "").slice(0, 16).replace("T", " ")
  )} · ${(archive.db_bytes / 1024).toFixed(0)} KB</p>`;
}

/* ---------- boot ---------- */

function renderAll({ animate = false } = {}) {
  const view = state.view;
  if (!view) return;
  renderTabs();
  const current = plan();
  renderTierTabs(view);
  renderPatienceTabs(view);
  renderFreshness(view);
  renderVerdicts(view, animate);
  renderBudget(view, animate);
  hideTip();
  renderMapTabs();
  renderMap(view);
  renderFamilyPicker(view);
  renderLadder(view);
  /* The panel quotes today's role picks, so it follows the tier switch and every refresh. */
  renderChartDetail();
  renderAgents(view);
  renderDrift(view.drift, view.drift_history, view.sources && view.sources.stupidlevel);
  renderLiveNerf(view);
  renderWaitFilter();
  renderModels(view);
  renderMethod(view);
  showPanel(state.panel || storedPanel() || PANELS[0].id);
}

function setShowAll(showAll) {
  state.showAll = showAll;
  const button = $("#toggle-all");
  button.setAttribute("aria-pressed", String(showAll));
}

async function fetchView(showAll) {
  const response = await fetch(`/api/view${showAll ? "?all=1" : ""}`, { cache: "no-store" });
  return response.json();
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
      state.families = [requestedKey, ...state.families.filter((key) => key !== requestedKey)]
        .slice(0, MAX_FAMILIES);
      state.modelNote = null;
    } else if (initial) {
      state.modelNote = absentModel(view, requestedKey);
    }
    state.focusKey = false;
  }
  state.view = view;

  const plans = view.plans || {};
  if (!plans[state.tier]) {
    const remembered = stored(TIER_STORAGE_KEY);
    state.tier = remembered && plans[remembered] ? remembered : view.default_tier;
  }
  if (!MAPS[state.map]) {
    // A link can name the chart (?map=time), so a colleague lands on the one being discussed.
    const linked = new URLSearchParams(location.search).get("map");
    const remembered = stored("kvasir.map");
    state.map = MAPS[linked] ? linked : MAPS[remembered] ? remembered : "cost";
    if (new URLSearchParams(location.search).get("market") === "1") {
      state.market = true;
      const button = $("#toggle-market");
      button.setAttribute("aria-pressed", "true");
    }
  }
  const levels = (view.patience || []).map((p) => p.id);
  if (!levels.includes(state.patience)) {
    const remembered = stored(PATIENCE_STORAGE_KEY);
    state.patience = levels.includes(remembered) ? remembered : view.default_patience;
  }

  renderAll({ animate: animate && !reducedMotion() });
  if (initial && requestedKey && state.panel === "models") {
    $("#models tbody .row-focus")?.scrollIntoView({ block: "center", inline: "nearest" });
  }
}

$("#toggle-all").addEventListener("click", () => {
  setShowAll(!state.showAll);
  load();
});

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

function renderModelNote() {
  const note = $("#model-note");
  if (!note) return;
  const absent = state.modelNote;
  note.hidden = !absent || state.showAll;
  note.textContent = "";
  if (note.hidden) return;
  if (!absent.open) {
    note.append(
      document.createTextNode(
        `The link names the model key “${absent.key}”, which no source on this page knows. The verdict below is unchanged.`
      )
    );
    return;
  }
  note.append(
    document.createTextNode(
      `${absent.label} is not on this board: ${absent.reason}. The verdict below is for the models we can start. `
    )
  );
  const button = document.createElement("button");
  button.type = "button";
  button.className = "text-link";
  button.textContent = "Open the full board to compare it";
  button.addEventListener("click", () => {
    state.focusKey = true;
    setShowAll(true);
    load();
  });
  note.append(button);
}

/* The market is context, not choice: it draws behind the board and changes no verdict — the
   switch above the cards is the one that opens the board itself. */
$("#toggle-market").addEventListener("click", (event) => {
  state.market = !state.market;
  event.currentTarget.setAttribute("aria-pressed", String(state.market));
  hideTip();
  renderMap(state.view);
});

$("#verdict-change").addEventListener("toggle", renderVerdictChange);

/* Clicks on dots and rungs open the shared detail panel. Delegation survives the re-renders. */
const scatter = $("#scatter");
scatter.addEventListener("click", (event) => {
  const hit = event.target.closest("[data-id]");
  if (hit) toggleVariant(hit.getAttribute("data-id"));
});
scatter.addEventListener("keydown", (event) => {
  const hit = event.target.closest("[data-id]");
  if (hit && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    toggleVariant(hit.getAttribute("data-id"));
  }
});
scatter.addEventListener("pointerover", (event) => {
  const hit = event.target.closest("circle.hit");
  if (hit) showTip(hit);
});
scatter.addEventListener("focusin", (event) => {
  const hit = event.target.closest("circle.hit");
  if (hit) showTip(hit);
});
scatter.addEventListener("pointerleave", hideTip);
scatter.addEventListener("focusout", hideTip);

/* ---------- light and dark ----------

   The brand's own switch (blinkneuron.eu): the stored choice wins, otherwise the system
   setting does, and the button offers the other one — a moon on the light face, a sun on the
   dark. The stylesheet does the painting; this only records the choice and keeps the button's
   label and the browser's theme colour honest. The button stays hidden without JavaScript,
   where it could do nothing. */
const THEME_KEY = "bn.theme";
const prefersDark = window.matchMedia("(prefers-color-scheme: dark)");

function activeTheme() {
  const chosen = stored(THEME_KEY);
  return chosen === "light" || chosen === "dark" ? chosen : prefersDark.matches ? "dark" : "light";
}

function paintTheme() {
  const theme = activeTheme();
  const button = $("#theme");
  button.hidden = false;
  button.dataset.effective = theme;
  button.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
  button.title = button.getAttribute("aria-label");
  $('meta[name="theme-color"]').content = theme === "dark" ? "#0b0e14" : "#fbfbfd";
  // Native UI (scrollbars, form controls) follows this hint too, not only the stylesheet.
  const chosen = stored(THEME_KEY);
  $('meta[name="color-scheme"]').content = chosen === "light" || chosen === "dark" ? chosen : "dark light";
}

$("#theme").addEventListener("click", () => {
  const next = activeTheme() === "dark" ? "light" : "dark";
  const apply = () => {
    document.documentElement.dataset.theme = next;
    store(THEME_KEY, next);
    paintTheme();
  };
  // The same cross-fade the tier switch uses, so the page changes face in one breath.
  if (document.startViewTransition && !reducedMotion()) document.startViewTransition(apply);
  else apply();
});
prefersDark.addEventListener("change", paintTheme);
paintTheme();

/* ---------- what's new, and the changelog ----------

   The changelog is data (kvasir/changelog.py, served at /api/changelog) and its newest entry
   is the app's version. The browser remembers the last version it showed — in localStorage,
   no cookie, nothing sent anywhere — and a returning visitor who has not seen the current one
   gets "What's new since your last visit" once. A first visit is not a return: it records the
   version silently, because everything on the page is new to them anyway.

   "Returning" is read before the first render, since rendering stores the open tab. */
const SEEN_KEY = "kvasir.seen";
const RETURNING = [SEEN_KEY, TIER_STORAGE_KEY, PATIENCE_STORAGE_KEY, PANEL_STORAGE_KEY, "kvasir.map"].some(
  (key) => stored(key) !== null
);
const UNKNOWN_SINCE_DAYS = 14;

function whereLabel(where) {
  const legacy = Object.hasOwn(LEGACY_PANELS, where.panel) ? LEGACY_PANELS[where.panel] : null;
  const panel = PANELS.find((p) => p.id === (legacy ? legacy.panel : where.panel));
  const chart = where.panel === "map" && where.map && MAPS[where.map] ? ` — ${MAPS[where.map].tab}` : "";
  return panel ? `Open ${panel.label}${legacy ? ` — ${legacy.label}` : chart}` : "";
}

function newsEntry(entry, open) {
  const items = entry.items
    .map((item) => {
      const go = item.where
        ? `<button class="text-link go" type="button" data-panel="${escapeHtml(item.where.panel)}"
             data-map="${escapeHtml(item.where.map || "")}">${escapeHtml(whereLabel(item.where))}</button>`
        : "";
      return `<li>${escapeHtml(item.text)}${go ? `<br>${go}` : ""}</li>`;
    })
    .join("");
  const date = new Date(entry.date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  return `<details class="news-entry" ${open ? "open" : ""}>
    <summary><span class="news-version">v${escapeHtml(entry.version)}</span>
      <b>${escapeHtml(entry.title)}</b><span class="dim news-date">${date}</span></summary>
    <ul>${items}</ul>
  </details>`;
}

function openNews(mode) {
  const news = state.news;
  const dialog = $("#news");
  if (!news || !dialog) return;
  const entries = news.entries;
  let shown = entries;
  let kicker = `Version ${news.version}`;
  let title = "Changelog";
  if (mode === "since") {
    const seen = stored(SEEN_KEY);
    const at = entries.findIndex((e) => e.version === seen);
    if (at > 0) {
      shown = entries.slice(0, at);
      kicker = `Since your last visit · v${seen} → v${news.version}`;
    } else {
      const newest = new Date(entries[0].date).getTime();
      shown = entries.filter((e) => newest - new Date(e.date).getTime() <= UNKNOWN_SINCE_DAYS * 86400000);
      kicker = `The last two weeks · now v${news.version}`;
    }
    title = "What's new";
  }
  $("#news-kicker").textContent = kicker;
  $("#news-title").textContent = title;
  $("#news-body").innerHTML = shown.map((entry, i) => newsEntry(entry, mode === "since" || i === 0)).join("");
  $("#news-all").hidden = mode !== "since" || shown.length === entries.length;
  $("#news-body").querySelectorAll(".go").forEach((button) => {
    button.addEventListener("click", () => {
      dialog.close();
      if (button.dataset.map && MAPS[button.dataset.map]) {
        state.map = button.dataset.map;
        store("kvasir.map", state.map);
        renderMapTabs();
        renderMap(state.view);
      }
      showPanel(button.dataset.panel, { scroll: true });
      $("#section-tabs").scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
    });
  });
  if (!dialog.open) dialog.showModal();
}

async function loadNews() {
  try {
    const response = await fetch("/api/changelog", { cache: "no-store" });
    state.news = await response.json();
  } catch {
    return; // the page works without it; the button simply stays hidden
  }
  const button = $("#version-link");
  button.textContent = `v${state.news.version} · What's new`;
  button.hidden = false;
  const seen = stored(SEEN_KEY);
  if (seen === state.news.version) return;
  if (!RETURNING) {
    store(SEEN_KEY, state.news.version);
    return;
  }
  openNews("since");
}

// Whichever way it closes — the button, Esc, the ×, a click on the backdrop — the current
// version counts as seen.
$("#news").addEventListener("close", () => {
  if (state.news) store(SEEN_KEY, state.news.version);
});
$("#news").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) event.currentTarget.close();
});
$("#news-close").addEventListener("click", () => $("#news").close());
$("#news-ok").addEventListener("click", () => $("#news").close());
$("#news-all").addEventListener("click", () => openNews("all"));
$("#version-link").addEventListener("click", () => openNews("all"));
$("#changelog-link").addEventListener("click", () => openNews("all"));

// The one orchestrated moment is the first paint: the three waits run against each other.
// The five-minute refresh redraws quietly.
load({ animate: true, initial: true }).then(loadNews);
setInterval(load, 5 * 60 * 1000);
