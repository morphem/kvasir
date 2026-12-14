/* Pure formatting: numbers, units, times and the lower-bound floor. No DOM and no page state —
   a function that needs the patience limits takes them as an argument, so a test can import
   this module in Node and call it with plain values. */

export const EFFORT_RANK = { low: 0, medium: 1, high: 2, xhigh: 3, max: 4 };
export const EFFORT_NAMES = { low: "Low", medium: "Medium", high: "High", xhigh: "Extra High", max: "Max" };

const absent = (value) => value === null || value === undefined;

export const usd = (value) => (absent(value) ? "—" : `$${value.toFixed(2)}`);
/* The Intelligence Index is a score, not a percentage: it is printed bare. */
export const idx = (value) => (absent(value) ? "—" : value.toFixed(1));
export const secs = (value) =>
  absent(value) ? "—" : value < 10 ? `${value.toFixed(1)} s` : `${Math.round(value)} s`;
export const num = (value) => (absent(value) ? "—" : value.toLocaleString("en-US"));
export const credits = (value) => (absent(value) ? "—" : Math.round(value).toLocaleString("en-US"));
export const percent = (value) => (absent(value) ? "—" : `${Math.round(value * 100)}%`);
export const shortTokens = (v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : `${Math.round(v)}`);
export const minutesText = (v) => (absent(v) ? "—" : `${v < 10 ? v.toFixed(1) : Math.round(v)} min`);
export const ceilingText = (minutes) => (absent(minutes) ? "any" : `${minutes} min`);

/* Credits for one index task, at the rate GitHub's pricing page quotes. */
export const taskCredits = (candidate, view) =>
  candidate && !absent(candidate.cost_usd) ? candidate.cost_usd / ((view && view.credit_usd) || 0.01) : null;

/* The Personal lens prices nothing in credits: a subscription has no credit rate, and AA's
   dollars per task are a benchmark cost, not a bill. */
export const isPersonal = (view) => Boolean(view && view.lens === "personal");

/* One index task in the lens's unit: { value, text } — credits for the organisation, AA dollars
   in Personal. `value` sorts and subtracts; `text` is what the page prints. */
export function taskCost(candidate, view) {
  if (!candidate || absent(candidate.cost_usd)) return { value: null, text: null };
  if (isPersonal(view)) return { value: candidate.cost_usd, text: usd(candidate.cost_usd) };
  const value = taskCredits(candidate, view);
  return { value, text: credits(value) };
}
export const taskUnit = (view) => (isPersonal(view) ? "AA $ / task" : "credits / task");
export const runUnit = (view) => (isPersonal(view) ? "AA $ / run" : "credits / run");
/* One coding-agent run's cost in the lens's unit, as text. */
export const runCost = (run, view) =>
  isPersonal(view) ? usd(run && run.cost_usd) : credits(run && run.per_run_credits);

export const firstAnswer = (candidate) => (candidate && candidate.speed ? candidate.speed.first_answer_seconds : null);

/* The subagent's score: the mean of AutomationBench and Terminal-Bench, or nothing. */
export const agentic = (c) =>
  c && !absent(c.automation_bench) && !absent(c.terminal_bench)
    ? Math.round(((c.automation_bench + c.terminal_bench) / 2) * 10) / 10
    : null;

export const terminalBenchLabel = (view) => (view && view.terminal_bench_label) || "Terminal-Bench";
export const frontierCodeLabel = (view) => (view && view.frontiercode_label) || "FrontierCode-AA 2.0";

export function ago(iso, now = Date.now()) {
  if (!iso) return "no data";
  const minutes = Math.round((now - new Date(iso).getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  return days === 1 ? "yesterday" : `${days} days ago`;
}

export function until(iso, now = Date.now()) {
  if (!iso) return null;
  const minutes = Math.round((new Date(iso).getTime() - now) / 60000);
  if (minutes <= 0) return "due now";
  if (minutes < 60) return `next in ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `next in ${hours} h ${rest} min` : `next in ${hours} h`;
}

export const dayMonth = (iso) =>
  iso ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" }) : "?";
export const longDate = (iso) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/* ---------- time per task ---------- */

export const loopMinutes = (c) =>
  c && c.speed ? c.speed.task_minutes : c && c.task_minutes !== undefined ? c.task_minutes : null;

/* The worker limits of the patience levels, in minutes: the ceilings a time is read against. */
export const ceilingsOf = (view) =>
  ((view && view.patience) || []).map((p) => p.worker).filter((minutes) => !absent(minutes));

export function timing(c) {
  if (!c) return { seconds: null, minutes: null, floor: null };
  const speed = c.speed || c;
  return {
    seconds: speed.task_seconds ?? null,
    minutes: speed.task_minutes ?? null,
    floor: speed.task_minutes_floor_from || null,
  };
}

/* Seconds decide a patience limit, minutes are for reading. Rounded to a tenth, 182 seconds
   reads "3.0 min" yet fails the 3-minute limit; within six seconds of a limit the minutes get
   two decimals, so the number shown agrees with the verdict. */
export function nearLimit(seconds, ceilings = []) {
  return ceilings.some((limit) => limit && seconds !== limit * 60 && Math.abs(seconds - limit * 60) < 6);
}

export function minutesFigure(c, ceilings = []) {
  const { seconds, minutes } = timing(c);
  if (seconds !== null && nearLimit(seconds, ceilings)) return (seconds / 60).toFixed(2);
  if (minutes === null) return null;
  return minutes < 10 ? minutes.toFixed(1) : `${Math.round(minutes)}`;
}

/* "1.4 min", "3.03 min", or "≥ 2.1 min" for a time borrowed from a lower effort. */
export function timeText(c, ceilings = []) {
  const figure = minutesFigure(c, ceilings);
  if (figure === null) return "—";
  return `${timing(c).floor ? "≥ " : ""}${figure} min`;
}

/* ---------- the clock: one time scale for the whole page ----------

   Minutes per task — the length of one loop — on one square-root scale shared by every card,
   so a one-minute task and a four-minute task stay apart and a fifteen-minute one still fits.
   The ticks are the patience ceilings: the limits a loop role has to beat. */
export const CLOCK_MAX_MIN = 16;
export const clockX = (minutes) => Math.min(1, Math.sqrt(Math.max(0, minutes) / CLOCK_MAX_MIN));

export function clockTicks(view) {
  const values = new Set();
  ((view && view.patience) || []).forEach((p) => {
    if (p.worker) [p.worker / 2, p.worker].forEach((v) => values.add(v));
  });
  return [...values].sort((a, b) => a - b);
}

/* A signed difference for the comparison: "+3.2", "−120", "±0". */
export function signed(value, digits = 1) {
  if (absent(value)) return "—";
  const rounded = Number(value.toFixed(digits));
  if (rounded === 0) return "±0";
  const text = Math.abs(rounded).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return `${rounded > 0 ? "+" : "−"}${text}`;
}
