/* The Budget panel: a day on the selected tier, what the merit-only shortlist would cost, and
   the most recent verdict change, read from the verdict log on demand. */

import { ceilingText, credits, longDate, num } from "./format.js";
import { $, escapeHtml, runCounters, tag } from "./dom.js";
import { ROLE_IDS, spareText } from "./view.js";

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

export function renderBudget(snap, animate) {
  const { view } = snap;
  const current = snap.current;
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

  const options = spareText(current, num);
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
    const perDay = slot.month_credits === undefined ? "—" : credits(slot.month_credits / assumptions.working_days);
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

  renderVerdictChange(snap);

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
    `variant that takes longer than ${ceilingText((assumptions.patience[snap.patience] || {}).worker)} ` +
    `per task cannot take either — the architect is exempt, because a plan is made once and on purpose. ` +
    `Code completions are not billed in credits, so they are not counted here.`;
}

/* ---------- recent verdict change ----------
   The verdict log (/api/recommendations) records a decision whenever a pick or its price moves.
   This compares model and effort per role, an empty seat included, for the selected tier and
   patience, and names the newest real switch. A record without this tier and patience, or
   without a role, is skipped for it — nothing is inferred for older records. The log holds the
   default board only, so the fold-out is hidden while the full board is open. The log is this
   panel's own data: read on demand, kept here, never part of the page state. */
const VERDICT_LOG_DAYS = 60;
let verdictLog = null;
let lastSnap = null;

async function loadVerdictLog() {
  const response = await fetch(`/api/recommendations?days=${VERDICT_LOG_DAYS}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const body = await response.json();
  verdictLog = { at: Date.now(), points: body.points || [] };
}

function seatsOf(record, tier, patience) {
  const seats = record.plans && record.plans[tier] && record.plans[tier][patience];
  if (!seats || typeof seats !== "object") return null;
  return ROLE_IDS.some((role) => role in seats) ? seats : null;
}

const seatId = (seat) => (seat ? `${seat.key}|${seat.effort}` : "");
const seatLabel = (seat) => (seat ? seat.label : "no pick");

/* Called on render and when the fold-out opens; a read in flight answers the latest render. */
export function renderVerdictChange(snap = lastSnap) {
  lastSnap = snap;
  const fold = $("#verdict-change");
  const body = $("#verdict-change-body");
  if (!fold || !body || !snap) return;
  fold.hidden = snap.showAll;
  if (snap.showAll || !fold.open) return;
  const stale = !verdictLog || Date.now() - verdictLog.at > 5 * 60 * 1000;
  if (stale) {
    if (!verdictLog) body.textContent = "Reading the verdict log…";
    loadVerdictLog().then(
      () => renderVerdictChange(),
      () => {
        body.textContent = "The verdict log could not be read just now.";
      }
    );
    if (!verdictLog) return;
  }
  const current = snap.current;
  const level = (snap.view.patience || []).find((p) => p.id === snap.patience);
  const where = current ? `${current.name} · ${(level || {}).label || snap.patience}` : snap.tier;
  const records = verdictLog.points
    .map((record) => ({ at: record.captured_at, seats: seatsOf(record, snap.tier, snap.patience) }))
    .filter((record) => record.seats);
  if (!records.length) {
    body.textContent = `The verdict log holds no record for ${where} in the last ${VERDICT_LOG_DAYS} days.`;
    return;
  }
  for (let i = records.length - 1; i > 0; i -= 1) {
    const before = records[i - 1].seats;
    const after = records[i].seats;
    const moved = ROLE_IDS.filter((role) => role in before && role in after && seatId(before[role]) !== seatId(after[role]));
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

export function initBudget() {
  $("#verdict-change").addEventListener("toggle", () => renderVerdictChange());
}
