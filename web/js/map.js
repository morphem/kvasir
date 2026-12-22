/* The Map panel: intelligence against cost, time, agentic score or tokens; the family lines;
   the tooltip; the selected variant's detail; the value ladder; and the two-variant comparison.

   Three charts, one frame, the way Artificial Analysis draws them: intelligence up, a
   measure of expense across, a split in each axis, and the top-left quadrant — smarter and
   cheaper, or smarter and quicker — tinted as the place to shop. The dotted line is the Pareto
   line: the variants nothing else beats on both axes at once.

   The board is what we can start. The rest of the market can be drawn behind it for scale,
   as hollow grey dots that never move the Pareto line and never enter a role.

   Switching charts moves the dots rather than redrawing them: each point is a group that
   keeps its identity between renders, and its position is a CSS transform, so the browser
   animates the move. */

import {
  EFFORT_NAMES, agentic, credits, idx, isPersonal, loopMinutes, minutesFigure, num, shortTokens, taskCost,
  taskCredits, terminalBenchLabel, timeText, timing, usd,
} from "./format.js";
import { $, copilotBadge, escapeHtml, routeBadge, scrollBehavior, tag } from "./dom.js";
import { eddaLink } from "./links.js";
import { CHARTS, radioGroup } from "./navigation.js";
import {
  candidateId, dominatorOf, families, familyHue, findCandidate, frontierIds, rolesPickingNow,
} from "./view.js";
import { compareVariants } from "./compare.js";
import { HISTORY_DAYS, historyMatches, historyUrl, summarizeHistory } from "./history.js";

const costX = (c) => (c.cost_usd > 0 ? c.cost_usd : null);
const costFmt = (v) => (v < 0.1 ? `$${v.toFixed(3).replace(/0+$/, "")}` : `$${v < 1 ? v.toFixed(2) : v}`);
const patienceLevel = (snap) => ((snap.view && snap.view.patience) || []).find((p) => p.id === snap.patience) || null;

export const MAPS = {
  cost: {
    title: "Intelligence against cost per task",
    axis: "COST OF ONE INDEX TASK (USD, LOG SCALE)",
    log: true,
    x: costX,
    missing: "is not priced yet",
    ticks: [0.005, 0.01, 0.03, 0.1, 0.3, 1, 3, 10],
    fmt: costFmt,
    split: () => ({ x: 1, label: "$1 a task" }),
    corner: "smarter and cheaper",
    sub: () =>
      "What one Intelligence Index task costs, per effort level. Left of $1 and above the middle " +
      "is where the value is. The loop roles live there; the architect may sit to the right on purpose. " +
      "Each half of the cost axis has its own scale, so $1 sits in the middle.",
  },
  time: {
    title: "Intelligence against time per task",
    axis: "TIME PER TASK (MINUTES)",
    log: false,
    x: (c) => loopMinutes(c),
    missing: "has no measured time per task",
    fmt: (v) => `${v}`,
    split: (domain, snap) => {
      const level = patienceLevel(snap);
      if (level && level.worker !== null) return { x: level.worker, label: `worker ≤ ${level.worker} min` };
      const middle = Math.round((domain[0] + domain[1]) / 2);
      return { x: middle, label: `${middle} min` };
    },
    corner: "smarter and quicker",
    sub: (snap) => {
      const level = patienceLevel(snap);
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
    title: "Agentic evaluations against cost per task",
    yAxis: "AGENTIC (AUTOMATIONBENCH + TERMINAL-BENCH)",
    y: (c) => agentic(c),
    missingY: "has no agentic score (it needs both AutomationBench and Terminal-Bench)",
    axis: "COST OF ONE INDEX TASK (USD, LOG SCALE)",
    log: true,
    x: costX,
    missing: "is not priced yet",
    ticks: [0.005, 0.01, 0.03, 0.1, 0.3, 1, 3, 10],
    fmt: costFmt,
    split: () => ({ x: 1, label: "$1 a task" }),
    corner: "better agent, cheaper",
    sub: (snap) =>
      `The subagent's chart: the mean of AutomationBench and ${terminalBenchLabel(snap.view)} — multi-step work ` +
      "across tools and a terminal — against what one index task costs. Only variants scored on both " +
      "appear. Each half of the cost axis has its own scale, so $1 sits in the middle.",
  },
  tokens: {
    title: "Intelligence against output tokens per task",
    axis: "OUTPUT TOKENS PER INDEX TASK (LOG SCALE)",
    log: true,
    x: (c) => (c.output_tokens > 0 ? c.output_tokens : null),
    missing: "has no output token count",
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

const present = (value) => value !== null && value !== undefined;
const yOf = (map) => map.y || ((c) => c.score);

/* Why a variant has no point on a chart, or null when it has one. */
export function missingOn(chartId, c) {
  const map = MAPS[chartId] || MAPS.cost;
  if (!present(yOf(map)(c))) return map.missingY || "has no Intelligence score";
  if (!present(map.x(c))) return map.missing;
  return null;
}

let actions = {};
let lastSnap = null;
const drawnHtml = new WeakMap(); // g.pt -> the markup it holds

/* Bound once to the stable roots; the contents are redrawn, the listeners stay. */
export function initMap(callbacks) {
  actions = callbacks;
  const scatter = $("#scatter");
  scatter.addEventListener("click", (event) => {
    const hit = nearestHit(event);
    if (hit && hit.hasAttribute("data-id")) actions.toggleVariant(hit.getAttribute("data-id"));
  });
  scatter.addEventListener("keydown", (event) => {
    const hit = event.target.closest("[data-id]");
    if (hit && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      actions.toggleVariant(hit.getAttribute("data-id"));
    }
  });
  scatter.addEventListener("pointermove", (event) => {
    const hit = nearestHit(event);
    if (hit) showTip(hit);
    else hideTip();
  });
  scatter.addEventListener("focusin", (event) => {
    const hit = event.target.closest("circle.hit");
    if (hit) showTip(hit);
  });
  scatter.addEventListener("pointerleave", hideTip);
  scatter.addEventListener("focusout", hideTip);

  // The panel can be drawn while it is hidden, when the frame has no width: centre the picks
  // when it first gets one.
  new ResizeObserver(() => centrePicks()).observe($(".scatter-wrap"));

  $("#toggle-market").addEventListener("click", () => actions.toggleMarket());
  $("#family-picker").addEventListener("click", (event) => {
    const chip = event.target.closest(".family-chip:not([disabled])");
    if (chip) actions.toggleFamily(chip.getAttribute("data-key"));
  });
  // The ladder folds out under the chart; a rung opens its variant on the cost chart above.
  $("#ladder").addEventListener("click", (event) => {
    const rung = event.target.closest(".rung");
    if (rung) actions.selectFromLadder(rung.getAttribute("data-id"));
  });
  $("#chart-detail").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const act = button.dataset.action;
    if (act === "close") actions.selectVariant(null);
    else if (act === "pin") actions.pin(button.dataset.id);
    else if (act === "unpin") actions.unpin();
    else if (act === "compare") actions.compareWith(button.dataset.id);
    else if (act === "chart") actions.setMap(button.dataset.chart, { focusDetail: true });
    else if (act === "history-retry") loadHistory();
    else if (button.classList.contains("family-row")) actions.toggleVariant(button.getAttribute("data-id"));
  });
  // Escape closes the detail from the chart or from inside it, and goes back to the point.
  $(".map-layout").addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !lastSnap?.selected) return;
    const id = lastSnap.selected;
    actions.selectVariant(null);
    $(`#scatter .hit[data-id="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
  });
  $("#compare").addEventListener("click", (event) => {
    if (event.target.closest('[data-action="clear-compare"]')) actions.clearCompare();
  });
}

export function renderMapTabs(snap) {
  const box = $("#map-tabs");
  if (!box) return;
  const options = Object.keys(MAPS).map((id) => ({
    cls: "map-tab",
    value: id,
    checked: snap.map === id,
    html: escapeHtml(CHARTS[id]),
  }));
  radioGroup(box, "map", options, (id) => actions.setMap(id));
}

export function renderFamilyPicker(snap) {
  const box = $("#family-picker");
  if (!box || !snap.view) return;
  const all = families(snap.view, snap.requestedKey);
  if (!all.length) {
    box.innerHTML = "";
    box.hidden = true;
    return;
  }
  const full = snap.families.length >= snap.maxFamilies;
  box.innerHTML =
    `<span class="eyebrow" style="align-self:center">Variant lines</span>` +
    all
      .map((family) => {
        const active = snap.families.includes(family.key);
        const blocked = !active && full;
        const hue = familyHue(snap.families, family.key);
        const levels = `${family.variants.length} effort ${family.variants.length === 1 ? "level" : "levels"}`;
        return `<button type="button" class="family-chip" data-key="${escapeHtml(family.key)}" title="${levels}"
            aria-pressed="${active}" ${blocked ? "disabled" : ""}
            ${active && hue ? `style="border-color:${hue};color:${hue}"` : ""}>
          <i style="background:${hue || "var(--dot)"}"></i>${escapeHtml(family.name)}
        </button>`;
      })
      .join("");
  box.hidden = false;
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

export function renderMap(snap) {
  lastSnap = snap;
  const { view } = snap;
  const svg = $("#scatter");
  if (!svg || !view) return;
  const chart = MAPS[snap.map] ? snap.map : "cost";
  const map = MAPS[chart];
  $("#map-title").textContent = map.title;
  $("#map-sub").textContent = map.sub(snap);
  const W = 1000;
  const H = 520;
  const pad = { l: 62, r: 24, t: 26, b: 58 };

  // The y axis is the Intelligence Index unless the chart names its own (the agentic one).
  const y = yOf(map);
  const drawn = (p) => present(p.x) && present(p.score);
  const board = view.candidates.map((c) => ({ c, id: candidateId(c), x: map.x(c), score: y(c) })).filter(drawn);
  const market = snap.market
    ? (view.market || []).map((m) => ({ c: m, id: `market|${m.key}`, x: map.x(m), score: y(m), ghost: true })).filter(drawn)
    : [];
  const all = [...board, ...market];
  if (!all.length) {
    svg.innerHTML = "";
    return;
  }

  // The split sits in the middle of both axes, so the four quadrants are four real areas and
  // the attractive one is a quarter of the chart, not a sliver. On x each half of the axis is
  // scaled on its own — minimum to split on the left, split to maximum on the right. The
  // subtitle says so; ordering is never changed.
  const xs = all.map((p) => p.x);
  const ys = all.map((p) => p.score);
  const tf = (v) => (map.log ? Math.log10(v) : v);
  const rawLo = Math.min(...xs);
  const rawHi = Math.max(...xs);
  const split = map.split([rawLo, rawHi], snap);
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
    const yy = sy(score);
    parts.push(`<line x1="${pad.l}" y1="${yy}" x2="${W - pad.r}" y2="${yy}" class="grid"/>`);
    parts.push(`<text x="${pad.l - 12}" y="${yy + 4}" class="tick-label" text-anchor="end">${score}</text>`);
  }
  // After the grid, so no grid line crosses the words.
  parts.push(`<text x="${pad.l + 10}" y="${pad.t + 18}" class="quad-label">${escapeHtml(map.corner)}</text>`);
  // The splits, named where they meet the axis.
  parts.push(`<line x1="${qx}" y1="${pad.t}" x2="${qx}" y2="${H - pad.b}" class="split"/>`);
  parts.push(`<line x1="${pad.l}" y1="${qy}" x2="${W - pad.r}" y2="${qy}" class="split"/>`);
  parts.push(`<text x="${qx + 6}" y="${H - pad.b - 8}" class="split-label">${escapeHtml(split.label)}</text>`);
  parts.push(`<text x="${pad.l - 44}" y="${(pad.t + H - pad.b) / 2}" class="axis-label" transform="rotate(-90 ${pad.l - 44} ${(pad.t + H - pad.b) / 2})" text-anchor="middle">${escapeHtml(map.yAxis || "INTELLIGENCE INDEX")}</text>`);
  parts.push(`<text x="${(pad.l + W - pad.r) / 2}" y="${H - 10}" class="axis-label" text-anchor="middle">${escapeHtml(map.axis)}</text>`);

  // Pareto line over the board only — what we can actually start — and only over measured
  // points: a variant drawn at its lower-bound time is an estimate, not a place on the line.
  const floored = (p) => chart === "time" && p.c.speed && p.c.speed.task_minutes_floor_from;
  const front = paretoOf(board.filter((p) => !floored(p)));
  if (front.length > 1) {
    parts.push(`<polyline class="pareto" points="${front.map((p) => `${sx(p.x)},${sy(p.score)}`).join(" ")}"/>`);
  }
  // Family lines: one model's efforts in order, drawn under the dots.
  families(view, snap.requestedKey).forEach((family) => {
    const hue = familyHue(snap.families, family.key);
    if (!hue) return;
    const path = family.variants
      .map((v) => ({ x: map.x(v), y: y(v) }))
      .filter((p) => present(p.x) && present(p.y))
      .map((p) => `${sx(p.x)},${sy(p.y)}`);
    if (path.length > 1) parts.push(`<polyline class="family-line" points="${path.join(" ")}" fill="none" style="stroke:${hue}" stroke-width="2" opacity=".85"/>`);
  });
  svg.querySelectorAll(":scope > :not(g.pts)").forEach((el) => el.remove());
  svg.insertAdjacentHTML("afterbegin", parts.join(""));

  // Points: persistent groups, moved by transform.
  let layer = svg.querySelector("g.pts");
  if (!layer) {
    layer = document.createElementNS("http://www.w3.org/2000/svg", "g");
    layer.setAttribute("class", "pts");
    // Appended once and never again: re-inserting a node cancels its CSS transitions, and the
    // points would jump. The frame is drawn before the layer, so the points stay on top.
    svg.append(layer);
  }
  // Every role a variant fills: two roles on one variant are one dot with a ring for the second.
  const picks = {};
  Object.entries((snap.current && snap.current.roles) || {}).forEach(([role, slot]) => {
    if (slot.pick) (picks[candidateId(slot.pick)] ||= []).push(role);
  });
  const onFront = new Set(front.map((p) => p.id));
  const efforts = {};
  view.candidates.forEach((c) => (efforts[c.key] = (efforts[c.key] || 0) + 1));
  const colour = { architect: "var(--violet)", worker: "var(--cyan)", subagent: "var(--sky)" };
  const ink = { architect: "var(--violet-text)", worker: "var(--cyan-text)", subagent: "var(--sky-text)" };

  // Labels: role picks always, Pareto points when there is room. Placed greedily so they do
  // not print over each other; a dot without a label still answers to hover. Dots are
  // obstacles too: a label printed over the next point on the Pareto line hid it.
  const placed = all.map((p) => ({ x0: sx(p.x) - 6, x1: sx(p.x) + 6, y0: sy(p.score) - 6, y1: sy(p.score) + 6 }));
  const inside = (box) => box.x0 >= pad.l && box.x1 <= W - pad.r && box.y0 >= pad.t;
  const overlaps = (box, o) => box.x0 < o.x1 && box.x1 > o.x0 && box.y0 < o.y1 && box.y1 > o.y0;
  const labelFor = (p, text, weight) => {
    const x = sx(p.x);
    const yy = sy(p.score);
    const width = text.length * (weight ? 7.4 : 6.6) + 4;
    const tries = [
      { dx: 11, dy: 4, anchor: "start" },
      { dx: -11, dy: 4, anchor: "end" },
      { dx: 0, dy: -12, anchor: "middle" },
      { dx: 0, dy: 20, anchor: "middle" },
    ];
    const boxOf = (t) => {
      const left = t.anchor === "start" ? x + t.dx : t.anchor === "end" ? x + t.dx - width : x - width / 2;
      return { x0: left, x1: left + width, y0: yy + t.dy - 12, y1: yy + t.dy + 3 };
    };
    for (const t of tries) {
      const box = boxOf(t);
      if (inside(box) && !placed.some((o) => overlaps(box, o))) {
        placed.push({ ...box, label: true });
        return t;
      }
    }
    // A role pick is always named, even over a neighbour's dot: it is the answer the chart is
    // for. Never over another label, though — two picks a hair apart printed on each other.
    if (weight) {
      for (const t of tries) {
        const box = boxOf(t);
        if (inside(box) && !placed.some((o) => o.label && overlaps(box, o))) {
          placed.push({ ...box, label: true });
          return t;
        }
      }
      return x > W - pad.r - width - 12 ? tries[1] : tries[0];
    }
    return null;
  };
  // Picks claim their label space first.
  const rank = (p) => (picks[p.id] ? 2 : onFront.has(p.id) ? 1 : 0);
  const order = [...all].sort((a, b) => rank(b) - rank(a));
  const seen = new Set();
  const marked = new Set([snap.pinned, snap.against].filter(Boolean));
  order.forEach((p) => {
    seen.add(p.id);
    const roles = (!p.ghost && picks[p.id]) || [];
    const role = roles[0];
    const hue = p.ghost ? null : familyHue(snap.families, p.c.key);
    const selected = snap.selected === p.id;
    let g = layer.querySelector(`g.pt[data-id="${CSS.escape(p.id)}"]`);
    const fresh = !g;
    if (fresh) {
      g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      g.setAttribute("class", "pt");
      g.dataset.id = p.id;
      layer.append(g);
    }
    // A role keeps its colour under a variant line: the line has its own.
    const fill = p.ghost ? "none" : role ? colour[role] : hue || "var(--dot)";
    const radius = role ? 7 : p.ghost ? 4 : hue ? 6 : 4.5;
    const edge = radius + 4 * Math.max(0, roles.length - 1); // where the role rings end
    const floor = !p.ghost && floored(p);
    let label = "";
    if (role) {
      const t = labelFor(p, p.c.label, true);
      if (t) label = `<text x="${t.dx}" y="${t.dy}" text-anchor="${t.anchor}" class="pt-label pick" style="fill:${ink[role]}">${escapeHtml(p.c.label)}</text>`;
    } else if (!p.ghost && (onFront.has(p.id) || hue)) {
      // A chip's dots read by effort alone, the chip giving the model — except a model with one
      // effort, whose lone "High" beside another model's line read as that model's.
      const text = hue && efforts[p.c.key] > 1 ? p.c.effort_label : p.c.label;
      const t = labelFor(p, text, false);
      if (t) label = `<text x="${t.dx}" y="${t.dy}" text-anchor="${t.anchor}" class="pt-label" ${hue ? `style="fill:${hue}"` : ""}>${escapeHtml(text)}</text>`;
    }
    const html = `
      <circle r="${radius}" style="fill:${floor ? "none" : fill}${
        floor ? `;stroke:${role ? colour[role] : hue || "var(--dim)"}` : ""
      }" class="${p.ghost ? "ghost" : role || hue ? "ring" : "dot"}"
        ${floor ? `stroke-width="2" stroke-dasharray="2 2"` : ""}/>
      ${roles
        .slice(1)
        .map((id, i) => `<circle r="${radius + 4 * (i + 1) - 1}" fill="none" style="stroke:${colour[id]}" stroke-width="2.5" pointer-events="none"/>`)
        .join("")}
      ${selected ? `<circle r="${edge + 3.5}" fill="none" style="stroke:var(--text)" stroke-width="1.8" pointer-events="none"/>` : ""}
      ${!selected && marked.has(p.id) ? `<circle r="${edge + 3.5}" fill="none" style="stroke:var(--text)" stroke-width="1.2" stroke-dasharray="3 2" pointer-events="none"/>` : ""}
      ${label}
      <circle class="hit" r="11" fill="transparent" ${p.ghost ? "" : `data-id="${escapeHtml(p.id)}" tabindex="0" role="button"`}
        aria-label="${escapeHtml(`${p.c.label}: ${idx(p.score)}, ${map.fmt(p.x)}`)}"/>`;
    // An unchanged dot keeps its nodes, and with them the keyboard focus.
    if (drawnHtml.get(g) !== html) {
      g.innerHTML = html;
      drawnHtml.set(g, html);
    }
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

  svg.insertAdjacentHTML(
    "beforeend",
    `<g id="crosshair" visibility="hidden" pointer-events="none">
      <line id="cross-x" class="cross"/><line id="cross-y" class="cross"/>
    </g>`
  );
  // The lines are drawn at their new place at once, so they fade in while the points travel.
  svg.classList.toggle("switched", Boolean(svg.dataset.chart) && svg.dataset.chart !== chart);
  if (svg.dataset.chart !== chart) centredOn = null;
  svg.dataset.chart = chart;
  centrePicks();
  svg.dataset.padL = pad.l;
  svg.dataset.baseY = H - pad.b;
  const keyMarket = $("#key-market");
  if (keyMarket) keyMarket.hidden = !market.length;
}

/* ---------- the phone's frame ----------
   On a phone the chart is wider than its frame and scrolls sideways. It opens on today's picks,
   not on the cheap end of the axis; after that the reader's own scroll position is kept, until
   the chart changes. */

let centredOn = null; // the chart the frame was last centred for

function centrePicks() {
  const wrap = $(".scatter-wrap");
  const svg = $("#scatter");
  if (!wrap || !wrap.clientWidth || !svg.dataset.chart || centredOn === svg.dataset.chart) return;
  centredOn = svg.dataset.chart;
  if (wrap.scrollWidth <= wrap.clientWidth) return;
  const xs = [...svg.querySelectorAll("g.pt:has(.pick)")].map((g) => Number(g.dataset.x));
  if (!xs.length) return;
  const middle = (Math.min(...xs) + Math.max(...xs)) / 2;
  wrap.scrollLeft = (middle * wrap.scrollWidth) / 1000 - wrap.clientWidth / 2;
}

/* ---------- map hover: one tooltip, one crosshair ---------- */

/* The dot a pointer means: the nearest centre within reach, not the topmost of two overlapping
   hit areas. The reach is at least 14 CSS pixels, so a small chart on a phone stays tappable. */
function nearestHit(event) {
  const svg = $("#scatter");
  const rect = svg.getBoundingClientRect();
  const scale = rect.width / 1000;
  if (!scale) return null;
  const x = (event.clientX - rect.left) / scale;
  const y = (event.clientY - rect.top) / scale;
  let best = null;
  let reach = Math.max(11, 14 / scale);
  svg.querySelectorAll("g.pt").forEach((g) => {
    const distance = Math.hypot(Number(g.dataset.x) - x, Number(g.dataset.y) - y);
    if (distance <= reach) {
      best = g;
      reach = distance;
    }
  });
  return best ? best.querySelector("circle.hit") : null;
}

function showTip(hit) {
  const snap = lastSnap;
  const svg = $("#scatter");
  const tip = $("#scatter-tip");
  const g = hit.closest("g.pt");
  if (!snap || !svg || !tip || !g) return;
  const id = g.dataset.id;
  const candidate = id.startsWith("market|")
    ? (snap.view.market || []).find((m) => `market|${m.key}` === id)
    : findCandidate(snap.view, id);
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
  const roles = ghost ? [] : rolesPickingNow(snap.current, candidate);
  const onFrontier = !ghost && frontierIds(snap.view).has(candidateId(candidate));
  tip.innerHTML = `
    <b>${escapeHtml(candidate.label)}</b>
    <span>${idx(candidate.score)} Intelligence · ${
      candidate.cost_usd
        ? isPersonal(snap.view)
          ? `${usd(candidate.cost_usd)} AA a task`
          : `${credits(taskCredits(candidate, snap.view))} credits a task`
        : "not priced"
    }</span>
    <span>${
      !present(minutes)
        ? "time per task not measured"
        : floor
        ? `at least ${minutesFigure(candidate, snap.ceilings)} min a task — untimed, ${escapeHtml(EFFORT_NAMES[floor] || floor)} takes that long`
        : `${timeText(candidate, snap.ceilings)} a task`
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

export function hideTip() {
  const tip = $("#scatter-tip");
  const cross = $("#crosshair");
  if (tip) tip.hidden = true;
  if (cross) cross.setAttribute("visibility", "hidden");
}

/* ---------- variant detail: what a clicked dot, rung, card or row opens ---------- */

/* The pin, or the compare button once another variant is pinned. */
function pinControls(snap, candidate) {
  const id = candidateId(candidate);
  const pinned = findCandidate(snap.view, snap.pinned);
  if (!pinned) {
    return `<button type="button" class="toggle" id="detail-pin" data-action="pin" data-id="${escapeHtml(id)}"
      aria-pressed="false">Pin for comparison</button>`;
  }
  if (candidateId(pinned) === id) {
    return `<button type="button" class="toggle" id="detail-pin" data-action="unpin" aria-pressed="true"
      title="Unpin">Pinned</button>
      <span class="dim pin-hint">Now open another variant — on the chart, the ladder or All models — to compare.</span>`;
  }
  return `<button type="button" class="toggle primary" id="detail-pin" data-action="compare" data-id="${escapeHtml(id)}"
    >Compare with ${escapeHtml(pinned.label)}</button>`;
}

/* A variant opened on a chart that has no point for it — unpriced on Cost, untimed on Time —
   says why, and offers the first chart that can draw it. Never a silent switch. */
function axisNote(snap, candidate) {
  const why = missingOn(snap.map, candidate);
  if (!why) return "";
  const other = Object.keys(MAPS).find((id) => id !== snap.map && !missingOn(id, candidate));
  return `<p class="note axis-note">Not on the ${escapeHtml(CHARTS[snap.map] || CHARTS.cost)} chart: ${escapeHtml(
    candidate.label
  )} ${escapeHtml(why)}.${
    other
      ? ` <button type="button" class="text-link" data-action="chart" data-chart="${other}">Show it on ${escapeHtml(
          CHARTS[other]
        )}</button>`
      : ""
  }</p>`;
}

export function renderChartDetail(snap) {
  const box = $("#chart-detail");
  if (!box) return;
  const { view } = snap;
  const candidate = findCandidate(view, snap.selected);
  $("#map-hint").hidden = Boolean(candidate);
  if (!candidate) {
    box.hidden = true;
    box.innerHTML = "";
    return;
  }
  const ceilings = snap.ceilings;
  const frontier = frontierIds(view);
  const onFrontier = frontier.has(candidateId(candidate));
  const dominator = onFrontier ? null : dominatorOf(view, candidate);
  const roles = rolesPickingNow(snap.current, candidate);
  const family = view.candidates
    .filter((c) => c.key === candidate.key)
    .sort((a, b) => (a.cost_uusd ?? 0) - (b.cost_uusd ?? 0));
  const floor = timing(candidate).floor;

  const standing = roles.length > 0 ? `<span class="badge">today's ${roles.join(" + ")}</span>` : "";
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
        <h3 id="detail-title">${escapeHtml(candidate.label)}</h3>
        ${eddaLink(view, candidate.key)}
      </div>
      <button type="button" class="toggle" data-action="close" aria-label="Close">×</button>
    </div>
    ${axisNote(snap, candidate)}
    <div class="badges">
      <span class="badge">${idx(candidate.score)} Intelligence</span>
      <span class="badge">${
        candidate.priced
          ? isPersonal(view)
            ? `${usd(candidate.cost_usd)} AA / task`
            : `${credits(taskCredits(candidate, view))} credits / task`
          : "not priced yet"
      }</span>
      <span class="badge" ${
        floor ? `title="Not timed — ${escapeHtml(EFFORT_NAMES[floor] || floor)} already takes this long: a lower bound"` : ""
      }>${
        !present(loopMinutes(candidate))
          ? "time not measured"
          : `${timeText(candidate, ceilings)} a task${floor ? " · lower bound" : ""}`
      }</span>
      ${candidate.output_tokens ? `<span class="badge">${num(candidate.output_tokens)} tokens out</span>` : ""}
      ${isPersonal(view) ? routeBadge(candidate, view.statuses) : copilotBadge(candidate.copilot)}
      ${frontierLine}
      ${standing}
    </div>
    <div class="pin-row">${pinControls(snap, candidate)}</div>
    ${
      dominator && !onFrontier
        ? `<p class="why">A cheaper variant (${escapeHtml(dominator.label)}) reaches ${idx(dominator.score)} for ${usd(
            dominator.cost_usd
          )} — this one only makes sense when you specifically want more than that and accept paying for it.</p>`
        : ""
    }
    ${
      family.length > 1
        ? `<div class="family">
             <div class="eyebrow">Every ${escapeHtml(candidate.label.split(" · ")[0])} effort level, cheapest first</div>
             ${family
               .map((variant) => {
                 const id = candidateId(variant);
                 const here = id === candidateId(candidate);
                 return `<button type="button" class="family-row ${here ? "here" : ""}" data-id="${escapeHtml(id)}">
                   <span class="headline">${escapeHtml(variant.effort_label)}${frontier.has(id) ? ' <i class="fmark cyan" title="On the value frontier">◆<span class="visually-hidden"> on the value frontier</span></i>' : ""}</span>
                   <span class="mono">${idx(variant.score)} · ${
                     variant.priced
                       ? isPersonal(view)
                         ? usd(variant.cost_usd)
                         : `${credits(taskCredits(variant, view))} cr`
                       : "unpriced"
                   } · ${timeText(variant, ceilings)}</span>
                 </button>`;
               })
               .join("")}
           </div>`
        : ""
    }
    ${historyFold(candidate)}`;
  historySnap = snap;
  bindHistory(box, candidate);
  box.hidden = false;
}

/* ---------- score and cost history ----------
   A closed disclosure in the variant detail. Nothing is requested until it is opened for the
   first time; selecting a point, or any other panel, sends no history request. One answer per
   variant is kept, so closing and opening again costs nothing. A late answer for a variant that
   is no longer selected is dropped. */

const historyCache = new Map(); // candidate id -> summary
let historyOpen = null; // the candidate id whose disclosure is open
let historyAsked = 0; // a counter: only the newest request may draw
let historyPending = null; // the candidate id whose answer is on its way
let historySnap = null; // the snapshot the detail was drawn from

function historyFold(candidate) {
  if (!candidate.effort) return "";
  const id = candidateId(candidate);
  return `<details class="fold history-fold" id="history-fold" data-id="${escapeHtml(id)}"${
    historyOpen === id ? " open" : ""
  }>
      <summary>Score and cost history <span class="dim">last ${HISTORY_DAYS} days, on request</span></summary>
      <div class="history-body" aria-live="polite"></div>
    </details>`;
}

function bindHistory(box, candidate) {
  const fold = box.querySelector("#history-fold");
  if (!fold) return;
  const id = candidateId(candidate);
  // `toggle` does not bubble, so it is bound on each drawn disclosure.
  fold.addEventListener("toggle", () => {
    historyOpen = fold.open ? id : null;
    if (fold.open) loadHistory();
  });
  if (fold.open) loadHistory();
}

function historyBody() {
  const fold = $("#history-fold");
  return fold ? { fold, body: fold.querySelector(".history-body") } : null;
}

async function loadHistory() {
  const found = historyBody();
  const candidate = historySnap && findCandidate(historySnap.view, historySnap.selected);
  if (!found || !candidate || found.fold.dataset.id !== candidateId(candidate)) return;
  const id = candidateId(candidate);
  if (historyCache.has(id)) {
    drawHistory(found.body, candidate, historyCache.get(id));
    return;
  }
  const url = historyUrl(candidate.key, candidate.effort);
  if (!url) return;
  found.body.innerHTML = '<p class="dim">Reading the archive…</p>';
  if (historyPending === id) return; // already asked: the answer draws into this disclosure
  historyPending = id;
  const ticket = ++historyAsked;
  let summary = null;
  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) throw new Error(`history ${response.status}`);
    const body = await response.json();
    if (!historyMatches(body, { key: candidate.key, effort: candidate.effort })) throw new Error("history mismatch");
    summary = summarizeHistory(body.points, { key: candidate.key, effort: candidate.effort });
  } catch {
    summary = null;
  }
  if (ticket === historyAsked) historyPending = null;
  const now = historyBody();
  // The selection moved on while the answer travelled: it belongs to nobody on screen now.
  if (ticket !== historyAsked || !now || now.fold.dataset.id !== id) return;
  if (!summary) {
    now.body.innerHTML = `<p class="dim">The history could not be read.
      <button type="button" class="toggle" data-action="history-retry">Retry</button></p>`;
    return;
  }
  historyCache.set(id, summary);
  drawHistory(now.body, candidate, summary);
}

function drawHistory(body, candidate, summary) {
  if (!summary.milestones) {
    body.innerHTML = `<p class="dim">No comparable readings of ${escapeHtml(candidate.label)} in the last ${HISTORY_DAYS} days.</p>`;
    return;
  }
  const lead =
    summary.milestones === 1
      ? "One reading: nothing has changed that it could be compared with."
      : summary.milestones > summary.shown
      ? `The ${summary.shown} latest of ${summary.milestones} readings where the score or the cost moved.`
      : "Each row is a reading where the score or the cost moved; unchanged readings are folded into the one before.";
  body.innerHTML = `
    <p class="dim history-lead">${escapeHtml(lead)} Dates are UTC. Readings under different index versions are
      never compared${summary.gaps ? ", and a reading without a version breaks the list" : ""}.</p>
    ${summary.segments
      .map(
        (segment) => `<h4 class="history-version">Intelligence Index v${escapeHtml(segment.version)}</h4>
        <table class="history-table">
          <thead><tr><th scope="col">Date (UTC)</th><th scope="col">Variant</th><th scope="col">Intelligence</th><th scope="col">USD per index task</th></tr></thead>
          <tbody>${segment.rows
            .map(
              (row) => `<tr><td class="mono">${escapeHtml(row.date)}</td><td>${escapeHtml(candidate.label)}</td><td class="mono">${escapeHtml(
                row.scoreText
              )}</td><td class="mono">${escapeHtml(row.costText)}</td></tr>`
            )
            .join("")}</tbody>
        </table>`
      )
      .join("")}`;
}

/* ---------- two variants side by side ----------
   The pinned variant on the left, the one compared with it on the right, one row per metric,
   the effort beside each name. The difference column is right minus left, and stays empty —
   with the reason — whenever the two numbers are not the same kind of measurement. */

function cell(side) {
  return `<td><span class="cmp-val">${escapeHtml(side.text)}</span>${
    side.note ? `<span class="cmp-note">${escapeHtml(side.note)}</span>` : ""
  }</td>`;
}

function deltaCell(delta) {
  const text = delta.reason ? `none — ${delta.reason}` : delta.text;
  return `<td class="cmp-delta ${delta.reason ? "dim" : ""}"><span class="cmp-delta-lead">Difference: </span>${escapeHtml(text)}</td>`;
}

function columnHead(side, pinned) {
  return `<th scope="col"><span class="cmp-name">${escapeHtml(side.name)}</span><em class="pick-effort">${escapeHtml(
    side.effort
  )}</em>${pinned ? '<span class="cmp-tag">pinned</span>' : ""}</th>`;
}

export function renderCompare(snap) {
  const box = $("#compare");
  if (!box) return;
  const a = findCandidate(snap.view, snap.pinned);
  const b = findCandidate(snap.view, snap.against);
  if (!a || !b || candidateId(a) === candidateId(b)) {
    box.hidden = true;
    box.innerHTML = "";
    return;
  }
  const model = compareVariants(a, b, { view: snap.view, ceilings: snap.ceilings });
  const version = snap.view.coding_agents && snap.view.coding_agents.benchmark_version;
  const coding = model.coding;
  box.innerHTML = `
    <div class="detail-head">
      <div>
        <div class="eyebrow">Side by side</div>
        <h3 id="compare-title">${escapeHtml(a.label)} <span class="dim">and</span> ${escapeHtml(b.label)}</h3>
      </div>
      <button type="button" class="toggle" data-action="clear-compare">Clear comparison</button>
    </div>
    <table class="compare-table" aria-labelledby="compare-title">
      <thead><tr>
        <th scope="col"><span class="visually-hidden">Measure</span></th>
        ${columnHead(model.left, true)}
        ${columnHead(model.right, false)}
        <th scope="col" class="cmp-delta-head">Difference<span class="cmp-note">right minus left</span></th>
      </tr></thead>
      <tbody>
        ${model.rows
          .map((row) => `<tr><th scope="row">${escapeHtml(row.label)}</th>${cell(row.left)}${cell(row.right)}${deltaCell(row.delta)}</tr>`)
          .join("")}
      </tbody>
      <tbody class="cmp-coding">
        <tr><th scope="row">Coding agent run<span class="cmp-note">Coding Agent Index${
          version ? ` v${escapeHtml(version)}` : ""
        } · a whole run</span></th>${
          coding.read
            ? `${cell({ text: coding.left.text, note: coding.left.minutes ? `${coding.left.minutes} a run, wall time` : "" })}${cell({
                text: coding.right.text,
                note: coding.right.minutes ? `${coding.right.minutes} a run, wall time` : "",
              })}${deltaCell(coding.delta)}`
            : `${cell({ text: "not read yet" })}${cell({ text: "not read yet" })}${deltaCell({ reason: "missing" })}`
        }</tr>
        <tr><th scope="row">Model card</th><td>${eddaLink(snap.view, a.key, "Card") || '<span class="dim">none on Edda</span>'}</td><td>${
          eddaLink(snap.view, b.key, "Card") || '<span class="dim">none on Edda</span>'
        }</td><td class="cmp-delta"></td></tr>
      </tbody>
    </table>
    ${
      coding.bifrost
        ? `<p class="cmp-bifrost"><a href="${escapeHtml(coding.bifrost)}" target="_blank" rel="noopener">Compare harness controls in Bifrost ↗</a>
            <span class="dim">Organisation mode: what each of the two harnesses above lets an organisation control.</span></p>`
        : ""
    }
    <p class="dim cmp-foot">All numbers are Artificial Analysis's, at the effort named on each column. A difference is
      shown only between two measured numbers of the same kind: never for a missing value, a lower-bound time, a
      speed measured at another effort, or coding runs at the nearest effort or in different harnesses or index versions.</p>`;
  box.hidden = false;
}

/* ---------- value ladder ---------- */

export function renderLadder(snap) {
  const box = $("#ladder");
  box.innerHTML = "";
  /* The frontier only: every variant, frontier or not, is in All models. */
  snap.view.ladder.forEach((rung) => {
    const id = `${rung.key}|${rung.effort}`;
    const cls = ["rung", rung.verdict || "fair", snap.selected === id ? "here" : ""].filter(Boolean).join(" ");
    /* The cheapest frontier rung has no step before it, so it introduces the ladder instead. */
    if (!rung.verdict) {
      box.append(
        tag(`<button type="button" class="${cls}" data-id="${escapeHtml(id)}">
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
      tag(`<button type="button" class="${cls}" data-id="${escapeHtml(id)}">
        <div><span class="headline">${escapeHtml(rung.label)}</span>
          <div class="step">from ${escapeHtml(rung.from_label)}: +${rung.delta_score_pp} pts for +${usd(rung.delta_cost_usd)} → <b>${usd(rung.usd_per_pp)} a point</b> — ${message}</div></div>
        <div class="price">${idx(rung.score)} · ${usd(rung.cost_usd)}</div>
      </button>`)
    );
  });
}

export function scrollToChart() {
  $("#scatter").scrollIntoView({ behavior: scrollBehavior(), block: "center" });
}

/* A selected dot opens its detail under the chart, often below the fold, where the click looked
   like it did nothing. Scroll only as far as the head of the detail needs, and never so far that
   the dot itself leaves the screen. `fromChart` first brings the chart under the tab strip, for a
   jump from a card or a table. */
export function revealDetail({ fromChart = false } = {}) {
  const box = $("#chart-detail");
  if (!box || box.hidden) return;
  box.parentElement.scrollTop = 0; // the side column may stand at its variant lines
  const strip = $("#section-tabs").offsetHeight + 12;
  const detail = box.getBoundingClientRect();
  const chart = $("#scatter").getBoundingClientRect();
  const dot = $(`#scatter g.pt[data-id="${CSS.escape(lastSnap?.selected || "")}"]`);
  const dotY = dot ? chart.top + (Number(dot.dataset.y) * chart.width) / 1000 : chart.top;
  // Beside the chart, the detail starts at the top of the layout; bring both in together.
  const beside = detail.left >= chart.right;
  const start = fromChart ? (beside ? $(".map-layout").getBoundingClientRect().top : chart.top) - strip : 0;
  const needed = beside ? 0 : detail.top + Math.min(detail.height, 220) - innerHeight;
  const limit = Math.max(start, dotY - strip - 24);
  // On a phone the detail is a sheet over the foot of the chart: keep the point above it.
  const sheet = getComputedStyle(box).position === "sticky";
  const under = sheet ? dotY + 48 - Math.min(detail.top, innerHeight - detail.height) : 0;
  const by = Math.min(Math.max(start, needed, under), limit);
  if (fromChart || by > 0) scrollBy({ top: by, behavior: scrollBehavior() });
  const wrap = $(".scatter-wrap");
  if (dot && wrap.scrollWidth > wrap.clientWidth) {
    const x = (Number(dot.dataset.x) * wrap.scrollWidth) / 1000;
    if (x < wrap.scrollLeft + 24 || x > wrap.scrollLeft + wrap.clientWidth - 24) {
      wrap.scrollTo({ left: x - wrap.clientWidth / 2, behavior: scrollBehavior() });
    }
  }
}
