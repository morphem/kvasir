/* Pure selectors over one /api/view payload: the plan for a tier and patience, the identity of
   a variant (key plus effort, never the display name), exact peers between roles, families,
   and the coding-agent runs of a variant. No DOM, no page state. */

import { EFFORT_RANK, isPersonal } from "./format.js";

export const ROLE_IDS = ["architect", "worker", "subagent"];

/* Family line colours, in activation order: none of them is a role's colour, so a line never
   reads as a role. Three is where distinct hues run out.
   Colours are the stylesheet's tokens, never hex here: the page has a light and a dark face,
   and a literal would stay dark on white. SVG takes them through style="", because a CSS
   variable is not allowed in a presentation attribute. */
export const FAMILY_HUES = ["var(--line-1)", "var(--line-2)", "var(--line-3)"];
export const MAX_FAMILIES = FAMILY_HUES.length;

export function familyHue(active, key) {
  const index = active.indexOf(key);
  return index === -1 ? null : FAMILY_HUES[index];
}

export function plan(view, tier, patience) {
  // Personal has no tiers: one plan per patience.
  if (view && view.lens === "personal") {
    const byPatience = view.plans_by_patience || {};
    return byPatience[patience] || Object.values(byPatience)[0] || null;
  }
  const plans = (view && view.plans) || {};
  const byPatience = plans[tier] || Object.values(plans)[0] || {};
  return byPatience[patience] || Object.values(byPatience)[0] || null;
}

export const candidateId = (c) => `${c.key}|${c.effort}`;

export function findCandidate(view, id) {
  if (!view || !id) return null;
  return view.candidates.find((c) => candidateId(c) === id) || null;
}

export function frontierIds(view) {
  return new Set((view ? view.ladder : []).map((rung) => `${rung.key}|${rung.effort}`));
}

/* The frontier rung that already beats this variant: the first one, walking up from the
   cheapest, whose score reaches it. A variant off the frontier is exactly a variant such a
   rung exists for — that is what "dominated" means here. */
export function dominatorOf(view, candidate) {
  return (view ? view.ladder : []).find((rung) => rung.score >= candidate.score) || null;
}

export const familyName = (candidates) => candidates[0].label.split(" · ")[0];

/* Every available or current model, as a chip that colours its dots. With two or more efforts it
   also draws a line, low to max. A model the source ran at one effort only still gets its chip.
   Alphabetical, so the list never reshuffles when scores move. */
export function families(view, requestedKey = null) {
  const groups = new Map();
  view.candidates.filter((c) => c.available || !c.deprecated || c.key === requestedKey).forEach((c) => {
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

/* The verdict as one sentence, with an effort on every model it names. The roles are grouped by
   exact variant; one model in every seat is named once. */
const DOES = { architect: "plan", worker: "work", subagent: "delegate" };

export function answerText(roles) {
  const seats = ROLE_IDS.map((id) => ({ id, pick: roles && roles[id] && roles[id].pick }));
  const groups = new Map();
  seats.filter((seat) => seat.pick).forEach(({ id, pick }) => {
    const key = candidateId(pick);
    if (!groups.has(key)) groups.set(key, { pick, does: [] });
    groups.get(key).does.push(DOES[id]);
  });
  if (!groups.size) return "";
  const parts = [...groups.values()];
  const name = familyName([parts[0].pick]);
  const empty = seats.filter((seat) => !seat.pick).map((seat) => DOES[seat.id]);
  const rest = empty.length ? ` No pick to ${empty.join(" or ")}.` : "";
  if (!empty.length && parts.length === 1) return `${parts[0].pick.label} for everything.`;
  const oneModel = parts.length > 1 && parts.every((part) => part.pick.key === parts[0].pick.key);
  const list = parts
    .map((part) => `${oneModel ? part.pick.effort_label : part.pick.label} to ${part.does.join(" and ")}`)
    .join(", ");
  return `${oneModel ? `${name}${empty.length ? "" : " for everything"}: ` : ""}${list}.${rest}`;
}

/* What the newest day with a switch changed, at one tier and patience. The sources arrive hours
   apart, so one release can move the roles in separate records: each role is compared across the
   whole day, in the reader's time zone, and a day that ends where it began is not a switch. A
   record without this tier, patience or role is skipped for it: nothing is inferred for older
   records. A price change alone is not a switch. */
export function lastSwitch(points, tier, patience) {
  const id = (seat) => (seat ? candidateId(seat) : "");
  const dayOf = (at) => new Date(at).toDateString();
  const records = (points || [])
    .map((point) => ({ at: point.captured_at, seats: point.plans?.[tier]?.[patience] }))
    .filter(({ seats }) => seats && ROLE_IDS.some((role) => role in seats));
  let day = null; // { at, roles: role -> { from, to } }, built from its newest record back
  const moved = () =>
    ROLE_IDS.filter((role) => day.roles[role] && id(day.roles[role].from) !== id(day.roles[role].to))
      .map((role) => ({ role, ...day.roles[role] }));
  for (let i = records.length - 1; i > 0; i -= 1) {
    const { at, seats: after } = records[i];
    const before = records[i - 1].seats;
    if (day && dayOf(at) !== dayOf(day.at)) {
      if (moved().length) break;
      day = null;
    }
    ROLE_IDS.forEach((role) => {
      if (!(role in before && role in after) || id(before[role]) === id(after[role])) return;
      day ??= { at, roles: {} };
      day.roles[role] = { from: before[role], to: (day.roles[role] || { to: after[role] }).to };
    });
  }
  if (day && moved().length) return { at: day.at, moved: moved() };
  return records.length ? { at: records[0].at, moved: [] } : null;
}

/* The roles this exact variant fills in a plan. */
export function rolesPickingNow(current, candidate) {
  const out = [];
  Object.entries((current && current.roles) || {}).forEach(([id, slot]) => {
    if (slot.pick && candidateId(slot.pick) === candidateId(candidate)) out.push(id);
  });
  return out;
}

/* The roles this model fills, at one effort or at any when `effort` is undefined. */
export function rolesForModel(current, key, effort) {
  if (!current || !current.roles) return [];
  return Object.entries(current.roles)
    .filter(([, slot]) => slot.pick && slot.pick.key === key && (effort === undefined || slot.pick.effort === effort))
    .map(([role]) => role);
}

/* One sentence for the worker when its model serves another role too: the exact same variant
   (one setting, two roles) said apart from the same model at another effort. */
export function sharedPickText(roles, pick) {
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
   One example per role, "or" between them: the spare is spent on one role at a time. */
export function spareText(current, fmt = (n) => n.toLocaleString("en-US")) {
  const extra = current.extra_per_day || {};
  const options = [
    extra.worker !== undefined && `${fmt(extra.worker)} more worker tasks`,
    extra.subagent !== undefined && `${fmt(extra.subagent)} extra subagent index tasks`,
    extra.architect !== undefined && `${fmt(extra.architect)} more plans`,
  ].filter(Boolean);
  return options.join(", or ");
}

export function samePicks(a, b) {
  const ids = (p) =>
    ROLE_IDS.map((role) => {
      const pick = p && p.roles && p.roles[role] && p.roles[role].pick;
      return pick ? candidateId(pick) : "";
    });
  const left = ids(a);
  const right = ids(b);
  return left.every(Boolean) && left.every((id, i) => id === right[i]);
}

export function sameAsTierText(view, tier, patience) {
  if (view && view.lens === "personal") return "";
  const current = plan(view, tier, patience);
  if (!current || current.pending) return "";
  const twins = (view.budget_tiers || [])
    .filter((other) => other.id !== tier && samePicks(current, plan(view, other.id, patience)))
    .map((other) => other.name);
  if (!twins.length) return "";
  const spare = spareText(current);
  return (
    `Same three picks as ${twins.join(" and ")} at this patience; the difference is spare capacity` +
    (spare ? ` — here each day also buys ${spare}.` : ".")
  );
}

/* ---------- coding-agent runs of one variant ----------
   A run is harness + model + effort. The exact runs are the rows of this model at this effort;
   without one, the nearest effort of the same model that was run is named — never an estimate.
   Every run carries the index version it was measured on. */

export function codingRuns(agents, key, effort) {
  const version = (agents && agents.benchmark_version) || null;
  return ((agents && agents.rows) || [])
    .filter((row) => row.key === key && row.effort === effort)
    .map((row) => ({ ...row, version: row.version || version }))
    .sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
}

export function codingRunFor(agents, candidate) {
  if (!agents || !candidate) return null;
  const exact = codingRuns(agents, candidate.key, candidate.effort);
  if (exact.length) return { exact: true, runs: exact, run: exact[0] };
  const rank = EFFORT_RANK[candidate.effort] ?? 9;
  const others = ((agents.rows || []).filter((row) => row.key === candidate.key))
    .map((row) => ({ ...row, version: row.version || agents.benchmark_version || null }))
    .sort(
      (a, b) =>
        Math.abs((EFFORT_RANK[a.effort] ?? 9) - rank) - Math.abs((EFFORT_RANK[b.effort] ?? 9) - rank) ||
        (b.score ?? -1) - (a.score ?? -1)
    );
  return { exact: false, runs: [], run: others[0] || null };
}

export const NONE_SELECTED = "Select at least one subscription";

/* Every plan left out: the roles are empty because of the reader's own switch, not the data. */
export function noneSelected(view) {
  const subs = view.subscriptions || [];
  return isPersonal(view) && subs.length > 0 && subs.every((s) => s.paused);
}
