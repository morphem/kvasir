/* Score and cost history of one variant: the pure part. No DOM, no page state — tested in Node.

   It answers one question the Budget panel cannot: did this exact variant get cheaper, or
   score differently, while the pick stayed where it was? So it lists readings, never a trend:

   - only points of the asked effort, in capture order;
   - a run of readings under one benchmark version is a segment, broken at every change of
     version (A → B → A is three segments) and at every reading with no known version, which is
     a gap: nothing is ever compared across one;
   - two different readings with the same capture time have no order, so neither is shown;
   - inside a segment a reading is kept only when its score or its cost moved (the first one is
     always kept), so an unchanged archive is one row, and a cost-only change is a row;
   - at most the five latest of those rows are shown, under the version that produced them.

   Money arrives as integer micro-dollars and becomes text only here, at display time. A
   missing value says so ("No score", "Unpriced"); it is never a zero. */

export const HISTORY_DAYS = 90;
export const HISTORY_LIMIT = 5;

const absent = (value) => value === null || value === undefined;
const known = (version) => (absent(version) || String(version).trim() === "" ? null : String(version));

export const scoreText = (score) => (absent(score) ? "No score" : Number(score).toFixed(1));
export const costText = (uusd) => (absent(uusd) ? "Unpriced" : `$${(Number(uusd) / 1_000_000).toFixed(2)}`);
export const utcDate = (iso) => String(iso || "").slice(0, 10);

/* The request for one variant: every parameter encoded, or null when the effort is missing. */
export function historyUrl(key, effort, days = HISTORY_DAYS) {
  if (!key || !effort) return null;
  const params = new URLSearchParams({ source: "artificialanalysis", model: key, effort, days: String(days) });
  return `/api/history?${params}`;
}

/* Does this response belong to the variant that asked? A late answer for another selection, or
   one for another source or effort, is not shown. */
export function historyMatches(body, { key, effort }) {
  return Boolean(
    body &&
      body.source === "artificialanalysis" &&
      body.model_key === key &&
      body.effort === effort &&
      Array.isArray(body.points)
  );
}

const sameReading = (a, b) => (a.score ?? null) === (b.score ?? null) && (a.cost_uusd ?? null) === (b.cost_uusd ?? null);

/* Readings of the asked effort with an unambiguous order: identical copies at one capture time
   become one; different readings at one capture time are all dropped. */
function ordered(points, effort) {
  const mine = (points || [])
    .filter((p) => p && p.effort === effort && p.captured_at)
    .map((p, i) => ({ p, i }))
    .sort((a, b) => (a.p.captured_at < b.p.captured_at ? -1 : a.p.captured_at > b.p.captured_at ? 1 : a.i - b.i))
    .map(({ p }) => p);
  const out = [];
  let dropped = 0;
  for (let i = 0; i < mine.length; ) {
    let j = i;
    while (j < mine.length && mine[j].captured_at === mine[i].captured_at) j += 1;
    const group = mine.slice(i, j);
    const first = group[0];
    const agree = group.every((p) => sameReading(p, first) && known(p.benchmark_version) === known(first.benchmark_version));
    if (agree) out.push(first);
    else dropped += group.length;
    i = j;
  }
  return { points: out, dropped };
}

/* { segments: [{ version, rows: [{ captured_at, date, score, cost_uusd, scoreText, costText }] }],
     readings, milestones, shown, gaps, conflicts } — segments oldest first, rows oldest first. */
export function summarizeHistory(points, { key, effort, limit = HISTORY_LIMIT } = {}) {
  const empty = { key, effort, segments: [], readings: 0, milestones: 0, shown: 0, gaps: 0, conflicts: 0 };
  if (!key || !effort) return empty;
  const { points: clean, dropped } = ordered(points, effort);

  const segments = [];
  let current = null;
  let gaps = 0;
  for (const point of clean) {
    const version = known(point.benchmark_version);
    if (version === null) {
      gaps += 1;
      current = null; // a gap: the next known reading starts afresh
      continue;
    }
    if (!current || current.version !== version) {
      current = { version, rows: [] };
      segments.push(current);
    }
    const last = current.rows[current.rows.length - 1];
    if (last && sameReading(last, point)) continue;
    current.rows.push({
      captured_at: point.captured_at,
      date: utcDate(point.captured_at),
      score: absent(point.score) ? null : point.score,
      cost_uusd: absent(point.cost_uusd) ? null : point.cost_uusd,
      scoreText: scoreText(point.score),
      costText: costText(point.cost_uusd),
    });
  }

  const milestones = segments.reduce((n, s) => n + s.rows.length, 0);
  let budget = Math.max(0, limit);
  const visible = [];
  for (let s = segments.length - 1; s >= 0 && budget > 0; s -= 1) {
    const rows = segments[s].rows.slice(-budget);
    budget -= rows.length;
    visible.unshift({ version: segments[s].version, rows });
  }
  return {
    key,
    effort,
    segments: visible,
    readings: clean.length - gaps,
    milestones,
    shown: Math.min(milestones, Math.max(0, limit)),
    gaps,
    conflicts: dropped,
  };
}
