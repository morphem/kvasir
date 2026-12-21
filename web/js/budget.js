/* The Budget panel: a day on the selected tier, what the merit-only shortlist would cost, and
   the most recent verdict change, read from the verdict log on demand. In Personal the same
   panel is "Subscriptions": each plan's evidence, its check time and a pause this browser remembers. */

import { EFFORT_NAMES, ago, ceilingText, credits, isPersonal, longDate, num, timeText, usd } from "./format.js";
import { $, escapeHtml, runCounters, tag } from "./dom.js";
import { parseBifrost } from "./links.js";
import { NONE_SELECTED, ROLE_IDS, noneSelected, spareText } from "./view.js";

let actions = {};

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
  const personal = isPersonal(view);
  $("#budget-org").hidden = personal;
  $("#subscriptions").hidden = !personal;
  if (personal) {
    renderSubscriptions(snap);
    renderVerdictChange(snap);
    return;
  }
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
  // The log holds the organisation's default board only: never shown beside Personal picks.
  const hide = snap.showAll || isPersonal(snap.view);
  fold.hidden = hide;
  if (hide || !fold.open) return;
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

export function initBudget(callbacks = {}) {
  actions = callbacks;
  $("#verdict-change").addEventListener("toggle", () => renderVerdictChange());
  $("#subscriptions").addEventListener("click", (event) => {
    const button = event.target.closest("[data-pause]");
    if (button && actions.togglePause) actions.togglePause(button.dataset.pause);
  });
}

/* ---------- Personal: subscriptions ----------
   One card per plan: the plan and its native client, whether its evidence is verified, how old
   the last check is, the documents it was read from, how many AA variants each status holds,
   and a Pause button that leaves the plan out — the same state as the deck's Subscriptions
   switch, remembered in this browser and never put in a shared link. No quota gauge: no plan
   publishes one, so the page says the remaining usage is unknown. */

const STATE_TEXT = {
  verified: ["ok", "Verified"],
  grace: ["warn", "Last check failed — evidence still valid"],
  unknown: ["bad", "Unknown — excluded from picks"],
};

function documentLinks(sub) {
  return (sub.documents || [])
    .filter((href) => /^https:\/\//.test(href))
    .map((href) => {
      const host = new URL(href).host;
      return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">${escapeHtml(host + new URL(href).pathname)} ↗</a>`;
    })
    .join(" · ");
}

function extractNote(sub) {
  const extract = sub.effort_extract;
  if (!extract) return "";
  const checked = (sub.rows || []).filter((row) => row.status === "included" && !row.family);
  const named = checked.filter((row) => (row.efforts || []).length);
  const unconfirmed = checked.filter((row) => !(row.efforts || []).length).map((row) => row.source_name);
  const levels = named
    .map((row) => `${escapeHtml(row.source_name)} ${escapeHtml(row.efforts.map((e) => EFFORT_NAMES[e] || e).join(", "))}`)
    .join("; ");
  const source = extract.plus_notes_reviewed
    ? `OpenAI documents Codex CLI efforts per model, not per plan: the Model selection guide names each model with an effort, and the Models page adds per-model statements${
        extract.reviewed ? "" : " (those changed since the review of " + escapeHtml(extract.captured_on) + ", so only the guide is read)"
      }. Documented for the CLI: ${levels || "none"}.`
    : "A Plus note about effort on the Models page changed since it was reviewed, so no Codex CLI effort is confirmed until it is reviewed again.";
  const appNotes = Object.entries(extract.plus_limits || {})
    .filter(([, limit]) => !(limit.surfaces || []).includes("cli"))
    .map(([key, limit]) => {
      const row = checked.find((r) => r.model_key === key);
      return `${escapeHtml(row ? row.source_name : key)} to ${escapeHtml(
        limit.efforts.map((e) => (e === "low" ? "Light" : EFFORT_NAMES[e] || e)).join(" and ")
      )}`;
    });
  const app = appNotes.length
    ? ` The ChatGPT desktop app and web limit Plus ${appNotes.join(", ")}; that note does not cover the CLI.`
    : "";
  return `<p class="why">${source}${app} In the CLI, check the levels you can select with <code>/model</code>. Any other effort${
    unconfirmed.length ? `, and every effort of ${escapeHtml(unconfirmed.slice(0, 4).join(", "))}${unconfirmed.length > 4 ? "…" : ""},` : ""
  } shows as <b>Check effort</b> and takes no role.</p>`;
}

function subscriptionCard(sub, statuses) {
  const [cls, text] = STATE_TEXT[sub.state] || STATE_TEXT.unknown;
  const counts = sub.variants || {};
  const checked = sub.last_success
    ? `last verified ${escapeHtml(ago(sub.last_success))}${sub.failing ? `; last attempt failed ${escapeHtml(ago(sub.last_run))}` : ""}`
    : "never read";
  const count = (status) =>
    `<span class="sub-count"><b>${num(counts[status] || 0)}</b> ${escapeHtml((statuses[status] || status).toLowerCase())}</span>`;
  return `<article class="sub-card ${sub.paused ? "paused" : ""}" aria-labelledby="sub-${escapeHtml(sub.id)}">
    <div class="sub-head">
      <div>
        <h3 id="sub-${escapeHtml(sub.id)}">${escapeHtml(sub.name)}</h3>
        <div class="dim">${escapeHtml(sub.client)}</div>
      </div>
      <button type="button" class="toggle" data-pause="${escapeHtml(sub.id)}" aria-pressed="${sub.paused}"
        aria-label="${escapeHtml(`${sub.paused ? "Resume" : "Pause"} ${sub.name}`)}">${sub.paused ? "Resume" : "Pause"}</button>
    </div>
    <p><span class="badge ${cls}">${escapeHtml(text)}</span>${sub.paused ? ' <span class="badge warn">Paused</span>' : ""}</p>
    <p class="dim sub-meta">${checked}${sub.expires_at && sub.state !== "unknown" ? ` · evidence valid until ${escapeHtml(longDate(sub.expires_at))}` : ""}</p>
    <p class="sub-counts">${count("included")}${count("check_effort")}${count("extra_charge")}${count("unknown")}</p>
    <p class="dim sub-meta">AA variants per status, deprecated ones included. Remaining usage unknown.</p>
    ${extractNote(sub)}
    ${sub.id === "claude-pro" ? '<p class="why">Fable runs on pay-as-you-go usage credits on Pro from the first request: <b>Extra charge</b>, never a role.</p>' : ""}
    ${sub.id === "google-ai-pro" ? '<p class="why">Claude models inside Antigravity are another vendor\'s route: shown as context, never planned.</p>' : ""}
    <p class="sub-docs">${documentLinks(sub)}</p>
  </article>`;
}

function renderSubscriptions(snap) {
  const { view } = snap;
  const box = $("#subscriptions");
  const hadFocus = box.contains(document.activeElement) ? document.activeElement.dataset.pause : null;
  const subs = view.subscriptions || [];
  const statuses = view.statuses || {};
  const current = snap.current;
  const bifrost = parseBifrost(view.bifrost_url || "");
  const verifiedLink =
    bifrost && bifrost.mode === "ind" && bifrost.sanctioned &&
    bifrost.providers.join(",") === "chatgpt-plan,claude-plan,google-ai-plan" &&
    bifrost.cmp.join(",") === "codex-cli,claude-code,antigravity-cli"
      ? bifrost.href
      : null;
  const rows = ROLE_IDS.map((id) => {
    const role = (view.tiers || []).find((r) => r.id === id) || { name: id, accent: "" };
    const slot = (current && current.roles && current.roles[id]) || {};
    const pick = slot.pick;
    return `<tr>
      <td><span class="tier-chip ${escapeHtml(role.accent || "")}">${escapeHtml(role.name)}</span></td>
      <td class="pick-cell">${escapeHtml(pick ? pick.label : "No pick")}</td>
      <td>${escapeHtml(pick && pick.personal ? pick.personal.plan_label : "—")}</td>
      <td class="num">${pick ? usd(pick.cost_usd) : "—"}</td>
      <td class="num">${pick ? escapeHtml(timeText(pick, snap.ceilings)) : "—"}</td>
    </tr>`;
  }).join("");
  box.innerHTML = `
    <div class="eyebrow">Personal · three $20 subscriptions</div>
    <h2>Subscriptions: what each plan includes, as its public documents say</h2>
    <p class="dim" style="margin:.5rem 0 0;max-width:80ch">
      A route is a plan, its native client and an effort the client documents. Only <b>Included</b> routes take a role.
      Evidence is valid for ${num(view.grace_hours)} hours after the last successful check; after that the plan is
      <b>Unknown</b> and leaves the picks — a failed read never counts as a removal. Pause a plan here or in the
      Subscriptions switch at the top to see the roles without it: this browser remembers the choice, and a
      shared link still opens all three plans.
    </p>
    <div class="sub-grid">${subs.map((sub) => subscriptionCard(sub, statuses)).join("")}</div>
    ${noneSelected(view) ? `<p class="note">${NONE_SELECTED}: every plan is paused, so no role is filled.</p>` : ""}
    <div class="table-scroll" tabindex="0" role="region" aria-label="Roles on the subscriptions">
      <table id="subscriptions-roles">
        <thead><tr><th>Role</th><th>Model</th><th>Plan · client</th><th class="num">AA $ / task</th><th class="num">Min / task</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <p class="dim" style="margin:1rem 0 0;font-size:.85rem">
      AA $ / task is Artificial Analysis's cost of one Intelligence Index task at API prices — a benchmark cost for
      comparing runs, not what a subscription bills, and no measure of how much of a plan's limit a task uses.
      Remaining usage unknown: no plan publishes a meter, so this page shows no quota.
    </p>
    ${
      verifiedLink
        ? `<p class="harness-line"><a href="${escapeHtml(verifiedLink)}" target="_blank" rel="noopener">Compare Codex CLI, Claude Code and Antigravity CLI in Bifrost ↗</a>
           <span class="dim">Personal mode, the three plans: what each client lets you control.</span></p>`
        : ""
    }`;
  if (hadFocus) box.querySelector(`[data-pause="${CSS.escape(hadFocus)}"]`)?.focus();
}
