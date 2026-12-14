/* Two variants side by side: the pure part. Which numbers go in the table, and when a
   difference between them may be printed at all. No DOM, no page state — tested in Node.

   The rule is the page's invariant applied to a subtraction: a difference is shown only
   between two measured numbers of the same kind. A missing value, a lower bound (an untimed
   effort held to a lower one's time), a speed borrowed from another effort, a coding run at
   the nearest effort instead of this one, or two runs in different harnesses or index versions
   all suppress it, and the row says why. */

import {
  EFFORT_NAMES, agentic, credits, firstAnswer, frontierCodeLabel, idx, isPersonal, percent, secs, signed,
  taskCredits, timeText, timing, usd, minutesText,
} from "./format.js";
import { bifrostPairHref } from "./links.js";
import { candidateId, codingRuns, codingRunFor } from "./view.js";

const absent = (value) => value === null || value === undefined;

/* One side of a metric: a value to subtract, the text to read, and whether it may be used. */
export function measured(value, text, { floor = false, borrowed = false, note = "" } = {}) {
  return { value: absent(value) ? null : value, text, floor, borrowed, note };
}

/* Right minus left, or the reason there is no difference to show. */
export function metricDelta(left, right, digits = 1) {
  if (!left || !right || left.value === null || right.value === null) return { value: null, reason: "missing" };
  if (left.floor || right.floor) return { value: null, reason: "lower bound" };
  if (left.borrowed || right.borrowed) return { value: null, reason: "other effort" };
  const value = Number((right.value - left.value).toFixed(digits));
  return { value, text: signed(value, digits), reason: null };
}

/* A coding run delta: only two exact-effort runs, same harness, same index version. */
export function codingDelta(left, right) {
  if (!left || !right || !left.run || !right.run) return { value: null, reason: "missing" };
  if (!left.exact || !right.exact) return { value: null, reason: "nearest effort" };
  if (left.run.harness !== right.run.harness) return { value: null, reason: "different harness" };
  if (!left.run.version || left.run.version !== right.run.version) {
    return { value: null, reason: "different index version" };
  }
  if (absent(left.run.score) || absent(right.run.score)) return { value: null, reason: "missing" };
  const value = Number((right.run.score - left.run.score).toFixed(1));
  return { value, text: signed(value, 1), reason: null };
}

/* When both variants ran at their own effort in one harness, compare that harness — the
   Copilot one first — instead of each one's best, so the two numbers can be subtracted. */
export function sharedHarness(agents, a, b) {
  const left = codingRuns(agents, a.key, a.effort);
  const right = codingRuns(agents, b.key, b.effort);
  const pairs = left
    .map((run) => [run, right.find((other) => other.harness === run.harness && other.version === run.version)])
    .filter(([, other]) => other);
  if (!pairs.length) return null;
  pairs.sort(
    ([x, xo], [y, yo]) =>
      Number(Boolean(y.copilot_harness)) - Number(Boolean(x.copilot_harness)) ||
      (y.score ?? 0) + (yo.score ?? 0) - ((x.score ?? 0) + (xo.score ?? 0))
  );
  return { left: pairs[0][0], right: pairs[0][1] };
}

/* Each variant's best run at its own effort, by the card's rule — only when it is unique. */
function bestExactRun(agents, candidate) {
  const found = codingRunFor(agents, candidate);
  if (!found || !found.exact || !found.run) return null;
  const [first, second] = found.runs;
  if (second && (second.score ?? null) === (first.score ?? null)) return null; // a tie names no harness
  return first;
}

/* "Compare harness controls in Bifrost": the two best exact runs' harnesses, in selection
   order, side by side in Bifrost's organisation view. Null for a nearest effort, a missing run,
   a tie, a harness without a verified Bifrost id, or the same harness twice. */
export function harnessCompareHref(agents, a, b) {
  if (!agents || !a || !b) return null;
  const left = bestExactRun(agents, a);
  const right = bestExactRun(agents, b);
  if (!left || !right) return null;
  return bifrostPairHref(left.bifrost_id, right.bifrost_id);
}

function codingSide(agents, candidate, forced) {
  const found = codingRunFor(agents, candidate);
  if (!found) return { exact: false, run: null, asked: candidate.effort_label };
  return { exact: found.exact, run: forced || found.run, asked: candidate.effort_label };
}

export function codingText(side) {
  if (!side || !side.run) return "Not run as a coding agent";
  const run = side.run;
  const parts = [
    `${idx(run.score)} in ${run.harness_label}`,
    `index v${run.version || "?"}`,
    absent(run.fallback_rate) ? "" : `fallback ${percent(run.fallback_rate)}`,
  ].filter(Boolean);
  return side.exact
    ? parts.join(" · ")
    : `Not run at ${side.asked}. Nearest: ${run.effort_label} — ${parts.join(" · ")}`;
}

function timeSide(c, ceilings) {
  const t = timing(c);
  if (t.minutes === null) return measured(null, "not timed");
  const value = t.seconds !== null ? t.seconds / 60 : t.minutes;
  return measured(value, timeText(c, ceilings), {
    floor: Boolean(t.floor),
    note: t.floor ? `lower bound: ${EFFORT_NAMES[t.floor] || t.floor} already takes this long` : "",
  });
}

function speedSide(c) {
  const speed = (c && c.speed) || {};
  if (!speed.tokens_per_second) return measured(null, "not measured");
  const borrowed = Boolean(speed.measured_effort && speed.measured_effort !== c.effort);
  return measured(speed.tokens_per_second, `${Math.round(speed.tokens_per_second)} tok/s`, {
    borrowed,
    note: borrowed ? `measured at ${EFFORT_NAMES[speed.measured_effort] || speed.measured_effort}` : "",
  });
}

function costSide(c, view) {
  // Personal: AA dollars only — a subscription has no credit rate.
  if (isPersonal(view)) {
    if (absent(c.cost_usd)) return measured(null, "not priced");
    return measured(c.cost_usd, `${usd(c.cost_usd)} AA`);
  }
  const cr = taskCredits(c, view);
  if (cr === null) return measured(null, "not priced");
  return measured(cr, `${credits(cr)} credits · ${usd(c.cost_usd)}`);
}

const scoreSide = (value, missing = "not run") => measured(value, absent(value) ? missing : idx(value));

/* The whole comparison: two columns, one row per metric, and the coding run apart. */
export function compareVariants(a, b, { view, ceilings = [] } = {}) {
  const metrics = [
    ["intelligence", "Intelligence", (c) => scoreSide(c.score, "not scored"), 1, ""],
    ["agentic", "Agentic score", (c) => scoreSide(agentic(c)), 1, ""],
    ["frontiercode", frontierCodeLabel(view), (c) => scoreSide(c.frontiercode), 1, ""],
    isPersonal(view)
      ? ["cost", "AA $ per index task", (c) => costSide(c, view), 2, " AA $"]
      : ["cost", "Cost per index task", (c) => costSide(c, view), 0, " credits"],
    ["time", "Decode time per task", (c) => timeSide(c, ceilings), 2, " min"],
    ["first", "First answer", (c) => {
      const value = firstAnswer(c);
      return measured(value, absent(value) ? "not measured" : secs(value));
    }, 1, " s"],
    ["speed", "Typing speed", speedSide, 0, " tok/s"],
  ];
  const rows = metrics.map(([id, label, side, digits, unit]) => {
    const left = side(a);
    const right = side(b);
    const delta = metricDelta(left, right, digits);
    if (delta.text) delta.text += unit;
    return { id, label, left, right, delta };
  });

  const agents = view && view.coding_agents;
  const shared = agents ? sharedHarness(agents, a, b) : null;
  const left = codingSide(agents, a, shared && shared.left);
  const right = codingSide(agents, b, shared && shared.right);
  const coding = {
    read: Boolean(agents),
    left: { ...left, text: codingText(left), minutes: left.run ? minutesText(left.run.wall_minutes) : null },
    right: { ...right, text: codingText(right), minutes: right.run ? minutesText(right.run.wall_minutes) : null },
    delta: codingDelta(left, right),
    bifrost: harnessCompareHref(agents, a, b),
  };
  return {
    left: { id: candidateId(a), key: a.key, name: a.label.split(" · ")[0], effort: a.effort_label, label: a.label },
    right: { id: candidateId(b), key: b.key, name: b.label.split(" · ")[0], effort: b.effort_label, label: b.label },
    rows,
    coding,
  };
}
