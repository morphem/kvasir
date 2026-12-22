/* Today's verdict: the tier and patience switches, the three role cards with their clocks,
   shared notes, coding-agent lines and property sheets, and the notes above the cards.
   The model name on a card is a button: it opens the map on that exact variant. */

import {
  EFFORT_NAMES, ceilingText, clockTicks, clockX, credits, frontierCodeLabel, idx, isPersonal, loopMinutes, minutesFigure,
  minutesText, num, runCost, runUnit, secs, terminalBenchLabel, timeText, usd,
} from "./format.js";
import { $, bar, escapeHtml, runCounters, tag } from "./dom.js";
import { eddaLink } from "./links.js";
import { radioGroup } from "./navigation.js";
import {
  NONE_SELECTED, answerText, candidateId, lastSwitch, noneSelected, plan, sameAsTierText, sharedPickText,
} from "./view.js";

let actions = {};

/* Bound once: the cards are redrawn on every switch, their root is not. */
export function initVerdicts(callbacks) {
  actions = callbacks;
  $("#verdicts").addEventListener("click", (event) => {
    const jump = event.target.closest("[data-jump]");
    if (jump) actions.jumpToMap(jump.dataset.jump);
  });
  // The cards are columns of one table, so their details open and close together. `toggle` does
  // not bubble: it is heard on the way down.
  $("#verdicts").addEventListener(
    "toggle",
    (event) => {
      if (!event.target.matches(".card-more") || event.target.open === moreOpen) return;
      moreOpen = event.target.open;
      document.querySelectorAll(".card-more").forEach((more) => (more.open = moreOpen));
    },
    true
  );
}

let moreOpen = false;

/* ---------- what changed ----------
   The verdict log (/api/recommendations) holds the organisation's default board only, so the line
   is never shown beside Personal picks or a full board. */
const LOG_DAYS = 60;
let log = null; // { at, points }
let logSnap = null;

async function readLog() {
  const response = await fetch(`/api/recommendations?days=${LOG_DAYS}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  log = { at: Date.now(), points: (await response.json()).points || [] };
}

function renderChange(snap = logSnap) {
  logSnap = snap;
  const line = $("#verdict-change");
  line.hidden = snap.showAll || isPersonal(snap.view) || !snap.current || Boolean(snap.view.pending);
  if (line.hidden) return;
  if (!log || Date.now() - log.at > 5 * 60 * 1000) {
    const first = !log;
    // The line is an extra: without the log it says nothing.
    readLog().then(() => renderChange(), () => {});
    if (first) return;
  }
  const change = lastSwitch(log.points, snap.tier, snap.patience);
  if (!change) {
    line.textContent = "";
    return;
  }
  const day = new Date(change.at).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
  const name = (seat) => (seat ? seat.label : "no pick");
  const groups = new Map();
  change.moved.forEach(({ role, from, to }) => {
    const text = `${name(from)} → ${name(to)}`;
    groups.set(text, [...(groups.get(text) || []), role]);
  });
  line.innerHTML = groups.size
    ? `<b>Changed ${escapeHtml(day)}</b>${[...groups]
        .map(([text, roles]) => {
          const who = roles.join(" and ");
          return ` · <span>${escapeHtml(`${who[0].toUpperCase()}${who.slice(1)}: ${text}`)}</span>`;
        })
        .join("")}`
    : `<b>No change</b> since ${escapeHtml(day)} at this setting`;
}

/* ---------- audience, tier and patience ---------- */

const LENS_OPTIONS = [
  { id: "organisation", name: "Organisation Copilot", sub: "AI-credit tiers" },
  { id: "personal", name: "Personal", sub: "3 subscriptions" },
];

/* The audience switch: one radio group above patience. Personal is never the saved default. */
export function renderLensTabs(snap) {
  const box = $("#lens-tabs");
  if (!box) return;
  radioGroup(
    box,
    "lens",
    LENS_OPTIONS.map((lens) => ({
      cls: "tier-tab",
      value: lens.id,
      checked: lens.id === snap.lens,
      html: `<b>${escapeHtml(lens.name)}</b><span>${escapeHtml(lens.sub)}</span>`,
    })),
    actions.setLens
  );
}

/* Personal: the three plans as one multi-select switch in the tier's place. Checked = the plan
   is in the pool; unchecked = paused. The Subscriptions cards toggle the same state. */
function renderPlanTabs(snap) {
  const box = $("#plan-tabs");
  const focused = box.contains(document.activeElement) ? document.activeElement.value : null;
  box.innerHTML = "";
  (snap.view.subscriptions || []).forEach((sub) => {
    const wrapper = document.createElement("template");
    const name = sub.name.replace(/^Paid /, "");
    const state = sub.paused ? "Left out" : sub.state === "unknown" ? "Unknown" : "In use";
    wrapper.innerHTML = `<label class="tier-tab">
      <input type="checkbox" name="plan" ${sub.paused ? "" : "checked"}>
      <b>${escapeHtml(name)}</b><span>${escapeHtml(state)}</span>
    </label>`.trim();
    const label = wrapper.content.firstElementChild;
    const input = label.querySelector("input");
    input.value = sub.id;
    input.addEventListener("change", () => actions.togglePause(sub.id, { from: "deck" }));
    box.append(label);
  });
  if (focused) box.querySelector(`input[value="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
}

export function renderTierTabs(snap) {
  const { view } = snap;
  const personal = isPersonal(view);
  $("#tier-tabs").hidden = personal;
  $("#plan-tabs").hidden = !personal;
  $("#tier-eyebrow").textContent = personal ? "Subscriptions" : "Monthly AI credits";
  if (personal) {
    $("#tier-tabs").innerHTML = "";
    renderPlanTabs(snap);
    $("#tier-note").textContent =
      "Remaining usage unknown: no plan publishes a meter, so nothing here is a quota. " +
      "Your selection is remembered in this browser; a shared link opens all three plans.";
    return;
  }
  $("#plan-tabs").innerHTML = "";
  const options = (view.budget_tiers || []).map((tier) => ({
    cls: "tier-tab",
    value: tier.id,
    checked: tier.id === snap.tier,
    html: `<b>${escapeHtml(tier.name)}</b>
      <span class="tier-sub"><span>${Math.round(tier.credits / 1000)}K<span class="visually-hidden"> credits</span></span><span class="tier-sep" aria-hidden="true"> · </span><span>$${num((plan(view, tier.id, snap.patience) || {}).usd)}</span></span>`,
  }));
  radioGroup($("#tier-tabs"), "tier", options, actions.setTier);

  const current = snap.current;
  // The provenance of the credit rate is a method question, not a header one.
  const twin = sameAsTierText(view, snap.tier, snap.patience);
  $("#tier-note").textContent = current
    ? `${num(current.credits)} credits a month · about $${num(current.usd)}${twin ? `. ${twin}` : ""}`
    : "";
}

/* Patience reads like the tier: a name, and underneath it the number it stands for — the
   longest one task may take the worker and the subagent. The architect is never on this clock. */
export function renderPatienceTabs(snap) {
  const box = $("#patience-tabs");
  if (!box) return;
  const options = (snap.view.patience || []).map((level) => ({
    cls: "tier-tab",
    value: level.id,
    checked: level.id === snap.patience,
    html: `<b>${escapeHtml(level.label)}</b>
      <span>${escapeHtml(level.worker === null ? "No limit" : ceilingText(level.worker))}</span>`,
  }));
  radioGroup(box, "patience", options, actions.setPatience);
}

function clock(snap, role, pick, ceiling, animate) {
  const minutes = loopMinutes(pick);
  const floorFrom = pick && pick.speed ? pick.speed.task_minutes_floor_from : null;
  const ticks = clockTicks(snap.view)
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
  const value = `${floorFrom ? "≥ " : ""}${minutesFigure(pick, snap.ceilings)}`;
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

/* What a role is for, on its card. */
function useFor(view, roles) {
  return `<div>${roles
    .map((role) => {
      const tasks = (view.tasks || []).filter((task) => task.tier === role.id).map((task) => task.label);
      if (!tasks.length) return "";
      return `<p class="use-for"><b>${roles.length > 1 ? escapeHtml(role.name) : "Use it for"}</b> ${escapeHtml(tasks.join(" · "))}</p>`;
    })
    .join("")}</div>`;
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
    `<b>${idx(r.score)}</b> · <b>${runCost(r, view)}</b> ${isPersonal(view) ? "AA $" : "credits"} · <b>${escapeHtml(
      minutesText(r.wall_minutes)
    )}</b> a run`;
  const where = (r) => `${escapeHtml(r.effort_label)} (${escapeHtml(r.harness_label)})`;
  let text;
  if (run.exact) {
    text = `As a coding agent: ${where(run)} — ${numbers(run)}.`;
  } else if (run.run) {
    text = `Not run as a coding agent at ${escapeHtml(run.asked_effort_label)}. Nearest: ${where(run)} — ${numbers(run)}.`;
  } else {
    text = "Not run as a coding agent.";
  }
  return `<p class="agent-run" title="${escapeHtml(title)}">${text}</p>`;
}

/* The card foot is a property sheet, not a bag of chips: fixed rows in a fixed order, and a
   missing value keeps its row, because an absent line is what breaks a column scan. */
function propertyRows(pick, snap) {
  const { view } = snap;
  const speed = pick.speed || {};
  const copilot = pick.copilot;
  const borrowed =
    speed.tokens_per_second && speed.measured_effort && speed.measured_effort !== pick.effort
      ? ` <span class="dim">at ${escapeHtml(speed.measured_effort)}</span>`
      : "";
  const scored = (value, label) =>
    value === null || value === undefined
      ? '<span class="dim">not run</span>'
      : `${value.toFixed(1)}% <span class="dim">${escapeHtml(label)}</span>`;

  const rows = [
    speed.tokens_per_second
      ? [
          "types",
          `<b class="cyan">${Math.round(speed.tokens_per_second)}</b> tok/s${borrowed}`,
          bar(speed.tokens_per_second / snap.scales.speed, "cyan-fill"),
        ]
      : ["types", '<span class="dim">not measured</span>', ""],
    speed.first_answer_seconds
      ? ["first answer", `${secs(speed.first_answer_seconds)} before it starts`, ""]
      : ["first answer", '<span class="dim">not measured</span>', ""],
    ["terminal", scored(pick.terminal_bench, terminalBenchLabel(view)), ""],
    ["automation", scored(pick.automation_bench, "AutomationBench"), ""],
    /* Coding context only: no role is chosen on it. A zero is a score, null is not run. */
    ["frontiercode", scored(pick.frontiercode, frontierCodeLabel(view)), ""],
    ["per task", `${usd(pick.cost_usd)}${pick.output_tokens ? ` · ${num(pick.output_tokens)} tokens out` : ""}`, ""],
    isPersonal(view)
      ? ["plan", escapeHtml((pick.personal && pick.personal.plan_label) || "—"), ""]
      : [
          "copilot",
          copilot ? `$${copilot.input_usd} / $${copilot.output_usd} per 1M` : '<span class="dim">not sold to us</span>',
          "",
        ],
  ];
  return `<dl class="props">${rows
    .map(([label, value, meter]) => `<dt>${label}</dt><dd><span class="val">${value}</span>${meter}</dd>`)
    .join("")}</dl>`;
}

/* Organisation: the credit price and what the tier buys. Animated counters, in credits. */
function organisationMetrics(role, slot) {
  return `<div class="metric"><b data-count="card-${role.id}-task" data-value="${slot.per_task_credits ?? ""}"></b><span>credits / task</span></div>
    ${
      role.id === "subagent"
        ? `<div class="metric"><b data-count="card-${role.id}-extra" data-value="${slot.extra_per_day ?? ""}"></b><span>extra index ${slot.extra_per_day === 1 ? "task" : "tasks"} / day</span></div>`
        : `<div class="metric"><b data-count="card-${role.id}-month" data-value="${slot.month_credits ?? ""}"></b><span>base credits / mo</span></div>`
    }`;
}

/* Personal: AA's dollars for one index task and for one coding-agent run, kept apart — both
   benchmark costs, neither a bill — and the plan the pick runs on. No counter: they are not credits. */
function personalMetrics(pick, slot, view) {
  const run = slot.agent_run;
  const runText = run && (run.exact || run.run) ? runCost(run, view) : "—";
  const route = pick.personal || {};
  return `<div class="metric"><b>${usd(pick.cost_usd)}</b><span>AA $ / task</span></div>
    <div class="metric" title="${escapeHtml(
      run && !run.exact && run.run ? `Nearest measured effort: ${run.effort_label}` : "One Coding Agent Index run"
    )}"><b>${runText}</b><span>${runUnit(view)}${run && !run.exact && run.run ? " ≈" : ""}</span></div>
    <div class="metric route"><b class="plan-name">${escapeHtml((route.plan_label || "").split(" · ")[1] || "—")}</b><span>${escapeHtml(
      (route.plan_label || "").split(" · ")[0] || "plan"
    )}</span></div>`;
}

function roleBand(...roles) {
  return `<div class="role-band">${roles
    .map(
      (role) => `<div class="role-half ${role.id}">
        <span class="role-name">${escapeHtml(role.name)}<span class="role-mode">${
          role.id === "subagent" ? "Delegated" : "Interactive"
        }</span></span>
        <span class="role-line">${escapeHtml(role.role)}</span>
      </div>`
    )
    .join("")}</div>`;
}

export function renderVerdicts(snap, animate) {
  const { view } = snap;
  const box = $("#verdicts");
  const current = snap.current;
  box.innerHTML = "";
  const roles = (current && current.roles) || {};
  // One exact variant in both loop roles is one answer, so it is one card. The roles stay two:
  // each keeps its name, its tasks and the score it was chosen on.
  const loops = ["worker", "subagent"].map((id) => roles[id] && roles[id].pick);
  const shared = Boolean(loops[0] && loops[1]) && candidateId(loops[0]) === candidateId(loops[1]);
  box.classList.toggle("two", shared);
  view.tiers.forEach((role) => {
    const slot = roles[role.id];
    if (!slot || (shared && role.id === "subagent")) return;
    const twin = shared && role.id === "worker" ? view.tiers.find((t) => t.id === "subagent") : null;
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
          ${roleBand(role)}
          <div class="pick-name dim">${
            view.pending ? "Not decided yet" : noneSelected(view) ? NONE_SELECTED : "No pick at this setting"
          }</div>
          <div class="card-text">
            <p class="why">${escapeHtml(slot.why || "")}</p>
            ${view.pending ? "" : limit}
          </div>
        </article>`)
      );
      return;
    }
    const effort = pick.effort === "default" ? "" : `<em class="pick-effort">${escapeHtml(pick.effort_label)}</em>`;
    const notes = [];
    const asides = []; // said on the card: when to use another role, or another effort
    const reasons = [slot.why || ""]; // said in the details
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
          `${timeText(quick, snap.ceilings)}${quick.task_minutes_floor_from ? " (not timed; a lower bound)" : ""}, ` +
          (isPersonal(view) ? `${usd(quick.cost_usd)} per AA task.` : `${credits(quick.per_task_credits)} credits a task.`)
      );
    }
    const delegate = twin ? roles.subagent : role.id === "subagent" ? slot : null;
    if (twin) reasons.push(`As the subagent: ${roles.subagent.why || ""}`);
    if (delegate && delegate.under_bar) {
      notes.push(`Under the agentic bar: nothing at ${idx(delegate.bar.score)} or more finishes within this patience.`);
    }
    if (slot.drift_replaced) {
      notes.push(`Drift veto: ${slot.drift_replaced} scores as well but is sliding on AI Stupid Level.`);
    }
    if (role.id === "worker" && !twin) {
      const peers = sharedPickText(roles, pick);
      if (peers) reasons.push(peers);
    }
    // The name opens the map on this exact variant; the effort stays beside it, outside the
    // button, so the badge reads the same on every card.
    const name = `<button type="button" class="pick-jump" data-jump="${escapeHtml(candidateId(pick))}"
        aria-label="${escapeHtml(`${pick.label}: show on the map`)}">${escapeHtml(pick.label.split(" · ")[0])}</button>`;
    box.append(
      tag(`<article class="card ${role.id} ${twin ? "shared" : ""}" style="view-transition-name:card-${role.id}">
        ${twin ? roleBand(role, twin) : roleBand(role)}
        <div class="pick-name">${name}${effort}</div>
        ${clock(snap, role.id, pick, slot.ceiling_minutes, animate)}
        <div class="metrics">
          ${
            role.id === "subagent"
              ? `<div class="metric"><b>${idx(slot.agentic_score)}</b><span>Agentic</span></div>`
              : `<div class="metric"><b>${idx(pick.score)}</b><span>Intelligence</span></div>`
          }
          ${twin ? `<div class="metric"><b>${idx(roles.subagent.agentic_score)}</b><span>Agentic</span></div>` : ""}
          ${isPersonal(view) ? personalMetrics(pick, slot, view) : organisationMetrics(role, slot)}
        </div>
        ${useFor(view, twin ? [role, twin] : [role])}
        <div class="card-text">
          ${notes.map((note) => `<p class="note">${escapeHtml(note)}</p>`).join("")}
          ${asides.map((aside) => `<p class="why">${escapeHtml(aside)}</p>`).join("")}
          ${agentRunLine(slot.agent_run, view)}
        </div>
        <details class="fold card-more" id="more-${role.id}" ${moreOpen ? "open" : ""}>
          <summary>Why this one, and every number</summary>
          <div class="card-text">
            ${reasons.filter(Boolean).map((reason) => `<p class="why">${escapeHtml(reason)}</p>`).join("")}
            ${eddaLink(view, pick.key)}
          </div>
          ${propertyRows(pick, snap)}
        </details>
      </article>`)
    );
  });
  runCounters(box, animate);

  $("#answer").textContent = view.pending
    ? "Not decided yet"
    : answerText(roles) || (noneSelected(view) ? NONE_SELECTED : view.ready ? "No pick at this setting" : "Collecting from the sources");
  renderChange(snap);
  renderLensBadge(snap);
  const allNote = $("#showing-all-note");
  allNote.hidden = !view.showing_all;
  allNote.textContent = isPersonal(view)
    ? "Showing models outside the three plans for comparison — they never take a role; the verdict below still uses included routes only."
    : "Showing models disabled for us or not sold by Copilot — verdicts below may include models we cannot run.";
  $("#toggle-all").textContent = isPersonal(view) ? "Show excluded models for comparison" : "Include models we cannot run";
  renderBenchmarkNote(view);
  renderPricingNote(view);
  renderModelNote(snap);

  const tier = current;
  const level = (view.patience || []).find((p) => p.id === snap.patience);
  const sub = $("#verdict-sub");
  sub.classList.toggle("note", noneSelected(view));
  if (isPersonal(view)) {
    const active = (view.subscriptions || []).filter((s) => !s.paused && s.state !== "unknown").length;
    sub.textContent = noneSelected(view)
      ? `${NONE_SELECTED}: every plan is left out, so no role is filled.`
      : !view.ready
      ? "Collecting from the sources — this page reloads itself every 5 minutes."
      : `Chosen on ${active} of 3 subscriptions at ${level ? level.label.toLowerCase() : snap.patience} patience, ` +
        "on included routes and documented efforts only. No budget: AA $ per task compares runs, and predicts no bill or quota.";
    return;
  }
  const where = tier
    ? `Sized inside the ${tier.name} tier at ${level ? level.label.toLowerCase() : snap.patience} patience`
    : "";
  // The pending message is the verdict while Copilot's model list is unread — a render must
  // not replace it with a sizing sentence about picks that do not exist.
  sub.textContent = view.pending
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

/* A persistent text badge: which audience the verdict answers for, and whether it is a
   hypothetical with the full board open. */
function renderLensBadge(snap) {
  const badge = $("#verdict-badge");
  if (!badge) return;
  const { view } = snap;
  const personal = isPersonal(view);
  const base = personal ? "Personal · 3 subscriptions" : `Organisation Copilot${snap.current && snap.current.name ? ` · ${snap.current.name}` : ""}`;
  badge.textContent = view.showing_all ? `${base} · all=1` : base;
  badge.className = `badge lens-badge ${view.showing_all ? "warn" : personal ? "personal" : "ok"}`;
}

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

/* Why a linked model is not on the default board, with an explicit button — never a silent
   switch to the full board, which would re-plan all nine plans with models we cannot run. */
function renderModelNote(snap) {
  const note = $("#model-note");
  if (!note) return;
  const absent = snap.modelNote;
  note.hidden = !absent || snap.showAll;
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
  const personal = isPersonal(snap.view);
  note.append(
    document.createTextNode(
      personal
        ? `${absent.label} has no included route on the three plans: ${absent.reason}. The verdict below uses included routes only. `
        : `${absent.label} is not on this board: ${absent.reason} — it is disabled or not offered for Organisation Copilot. ` +
            "The verdict below is for the models we can start. "
    )
  );
  const button = document.createElement("button");
  button.type = "button";
  button.className = "text-link";
  button.textContent = personal ? "Show excluded models for comparison" : "Open the full board to compare it";
  button.addEventListener("click", actions.openFullBoardForModel);
  note.append(button);
  if (absent.personal) {
    // A deliberate link, never a silent switch: the Personal lens is another audience.
    const link = document.createElement("a");
    link.className = "text-link";
    link.href = `/?lens=personal&model=${encodeURIComponent(absent.key)}#map`;
    link.textContent = "Open it in Personal";
    note.append(document.createTextNode(" · "), link);
  }
}
