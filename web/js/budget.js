/* The Budget panel: a day on the selected tier, and what the merit-only shortlist would cost. In Personal the same
   panel is "Subscriptions": each plan's evidence, its check time and a pause this browser remembers. */

import { EFFORT_NAMES, ago, ceilingText, credits, isPersonal, longDate, num, timeText, usd } from "./format.js";
import { $, escapeHtml, notesHtml, runCounters, tag } from "./dom.js";
import { modelName, parseBifrost } from "./links.js";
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
    ? "A seat on the base day is empty at this setting, so no base day is costed and no spare capacity is claimed."
    : `${num(assumptions.tasks_per_day)} tasks — the base day the models are sized on — take ` +
      `${credits(current.base_day_credits)} of the ${credits(day)} credits (${used.toFixed(0)}%).` +
      (options
        ? ` The other ${credits(current.spare_day_credits)} are there to be used: each day they buy ${options}. ` +
          "Unused credits buy nothing."
        : "");
  const reference = $("#budget-reference");
  reference.hidden = Boolean(current.pending);
  reference.textContent = current.pending ? "" : referenceText(current);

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
        <td>${slot.pick ? modelName(view, slot.pick.key, label) : escapeHtml(label)}</td>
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

  const limit = (assumptions.patience[snap.patience] || {}).worker;
  const shares = assumptions.budget_shares;
  $("#budget-assumptions").innerHTML = notesHtml([
    [
      "The base day",
      `The models are sized on ${assumptions.tasks_per_day} agent tasks a day ` +
        `(${num(assumptions.tasks_by_role.architect / assumptions.working_days)} planning, ` +
        `${num(assumptions.tasks_by_role.worker / assumptions.working_days)} ordinary), ×${assumptions.overhead} for chat ` +
        `and retries, split ${Math.round(shares.architect * 100)}/${Math.round(shares.worker * 100)} between the architect ` +
        "and the worker. It is the smallest day worth planning for, not a forecast.",
    ],
    [
      "The spare credits",
      `A tier is ${assumptions.working_days} working days of credits, to be used up: credits left at the end of the month ` +
        "pool back and buy nothing. What the day buys past the base day is shown per role, as if spent on that role " +
        `alone, ×${assumptions.overhead} included.`,
    ],
    [
      "The time limit",
      (limit
        ? "The worker and the subagent are the loops, so at this patience a variant that takes longer than " +
          `${ceilingText(limit)} a task cannot take either. The architect is exempt: a plan is made once and on purpose. ` +
          "Past the limit money buys more runs in parallel, not a better loop model."
        : "At any pace no role has a limit. Set one above the verdict to keep slow variants out of the worker and the " +
          "subagent, the loops."),
    ],
    [
      "A task",
      "One Artificial Analysis Intelligence Index task, averaged over its evaluations. Code completions are not billed " +
        "in credits, so they are not counted here.",
    ],
  ]);
}

export function initBudget(callbacks = {}) {
  actions = callbacks;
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
  return `<details class="fold" data-keep="efforts-${escapeHtml(sub.id)}"><summary>Which efforts count, and why</summary>
    <p class="why">${source}${app} In the CLI, check the levels you can select with <code>/model</code>. Any other effort${
    unconfirmed.length ? `, and every effort of ${escapeHtml(unconfirmed.slice(0, 4).join(", "))}${unconfirmed.length > 4 ? "…" : ""},` : ""
  } shows as <b>Check effort</b> and takes no role.</p></details>`;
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
  const open = [...box.querySelectorAll("details[open]")].map((fold) => fold.dataset.keep);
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
      <td>${pick ? modelName(view, pick.key, pick.label) : "No pick"}</td>
      <td>${escapeHtml(pick && pick.personal ? pick.personal.plan_label : "—")}</td>
      <td class="num">${pick ? usd(pick.cost_usd) : "—"}</td>
      <td class="num">${pick ? escapeHtml(timeText(pick, snap.ceilings)) : "—"}</td>
    </tr>`;
  }).join("");
  box.innerHTML = `
    <div class="eyebrow">Personal · three $20 subscriptions</div>
    <h2>Subscriptions: what each plan includes, as its public documents say</h2>
    <div class="panel-intro">
      <p>A route is a plan, its native client and an effort the client documents. Only <b>Included</b> routes take a role.
        Evidence is valid for ${num(view.grace_hours)} hours after the last successful check; after that the plan is
        <b>Unknown</b> and leaves the picks — a failed read never counts as a removal.</p>
      <p>Pause a plan here or in the Subscriptions switch at the top to see the roles without it. This browser
        remembers the choice, and a shared link still opens all three plans.</p>
    </div>
    <div class="sub-grid">${subs.map((sub) => subscriptionCard(sub, statuses)).join("")}</div>
    ${noneSelected(view) ? `<p class="note">${NONE_SELECTED}: every plan is paused, so no role is filled.</p>` : ""}
    <div class="table-scroll" tabindex="0" role="region" aria-label="Roles on the subscriptions">
      <table id="subscriptions-roles">
        <thead><tr><th>Role</th><th>Model</th><th>Plan · client</th><th class="num">AA $ / task</th><th class="num">Min / task</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="panel-notes">${notesHtml([
      [
        "AA $ / task",
        "Artificial Analysis's cost of one Intelligence Index task at API prices: a benchmark cost for comparing runs, " +
          "not what a subscription bills.",
      ],
      [
        "Remaining usage unknown",
        "No plan publishes a meter, so this page shows no quota. The cost says nothing about how much of a plan's " +
          "limit a task uses.",
      ],
    ])}</div>
    ${
      verifiedLink
        ? `<p class="harness-line"><a href="${escapeHtml(verifiedLink)}" target="_blank" rel="noopener">Compare Codex CLI, Claude Code and Antigravity CLI in Bifrost ↗</a>
           <span class="dim">Personal mode, the three plans: what each client lets you control.</span></p>`
        : ""
    }`;
  open.forEach((id) => box.querySelector(`[data-keep="${CSS.escape(id)}"]`)?.setAttribute("open", ""));
  if (hadFocus) box.querySelector(`[data-pause="${CSS.escape(hadFocus)}"]`)?.focus();
}
