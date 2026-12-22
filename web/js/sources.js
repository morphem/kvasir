/* Sources: the freshness strip and its fold, Method, the archived drift table and the
   LiveNerf note.

   Verdict first: on a phone five chips used to push the first pick below the fold. Only what
   needs attention stays above the verdict — a failing or overdue source or an
   assumed credit rate. Every source, with its link, age and next poll, is in the disclosure
   under the cards, and its summary says how many are current. */

import { ago, ceilingText, dayMonth, frontierCodeLabel, isPersonal, num, terminalBenchLabel, until } from "./format.js";
import { $, escapeHtml, makeSortable, notesHtml, roleChips, tag } from "./dom.js";
import { modelName } from "./links.js";

/* AI Stupid Level is retired (its data API became paid-only on 2026-11-26). Its last reading
   stays on the page, always with its date, and never reads as current. */
function driftArchive(view) {
  const source = view && view.sources && view.sources.stupidlevel;
  return source && source.retired ? source : null;
}

function sourceState(source) {
  if (source.retired) return "retired";
  if (source.last_error) return "bad";
  const overdue =
    source.last_run &&
    (Date.now() - new Date(source.last_run).getTime()) / 60000 > source.interval_minutes * 2.5;
  if (overdue || !source.captured_at) return "stale";
  return "ok";
}

/* "failed 1/8 in 7 d · 3/240 in 30 d": failed attempts of all attempts, retries included,
   in rolling UTC windows. */
function failureCounts(source) {
  const n = (value) => Number(value) || 0;
  return `failed ${n(source.failures_7d)}/${n(source.runs_7d)} in 7 d · ${n(source.failures_30d)}/${n(source.runs_30d)} in 30 d`;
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
  const due = (source.retry_pending ? "retry " : "") + (until(source.next_run) || every);
  // Failure counts belong to the detail list, never to the alert strip above the verdict.
  const counts = full && source.runs_7d != null ? ` · ${failureCounts(source)}` : "";
  const why = source.last_error ? ` Last error: ${source.last_error}` : "";
  const dot = status === "bad" ? "bad" : status === "stale" ? "stale" : "";
  const word = status === "bad" ? "failing · " : status === "stale" && source.captured_at ? "stale · " : "";
  return tag(`<a class="chip" href="${escapeHtml(source.url)}" target="_blank" rel="noopener"
         title="${escapeHtml(source.label)} — last change ${escapeHtml(ago(source.captured_at))}, ${escapeHtml(due)}, polled ${every}.${escapeHtml(why)}">
         <i class="dot ${dot}"></i>${escapeHtml(source.label)}
         <b class="dim" style="font-weight:400">${escapeHtml(
           word + (source.captured_at ? ago(source.captured_at) : "not read yet")
         )}${
           full ? ` · ${escapeHtml(due)}${escapeHtml(counts)}` : ""
         }</b>
       </a>`);
}

export function renderFreshness(snap) {
  const { view } = snap;
  const sources = view.sources || {};
  const alerts = $("#freshness");
  const all = $("#freshness-all");
  alerts.innerHTML = "";
  all.innerHTML = "";
  const counts = { ok: 0, bad: 0, stale: 0, retired: 0 };
  Object.values(sources).forEach((source) => {
    const status = sourceState(source);
    counts[status] += 1;
    if (status === "bad" || status === "stale") alerts.append(sourceChip(source));
    all.append(sourceChip(source, { full: true }));
  });
  // The tier layer divides by this rate: when GitHub's sentence did not parse, say so up front.
  if (!isPersonal(view) && view.ready && !view.credit_usd_verified && view.credit_usd != null) {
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

/* ---------- archived drift ---------- */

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

export function renderDrift(snap) {
  const view = snap.view || {};
  const drift = view.drift || [];
  const history = view.drift_history;
  const source = view.sources && view.sources.stupidlevel;
  // The score column and the sparklines come from different endpoints of the same site, and
  // since September they fail apart: scores went key-only, the run history stayed open. If
  // half the section is frozen, the section has to say which half.
  const stale = $("#drift-stale");
  const archive = source && source.retired ? source : null;
  const live = Boolean(view.drift_live);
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
    const untrusted = view.drift_trusted === false;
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
    if (reason && !snap.showAll) return;
    const marks = [
      row.stale ? "· not refreshed" : "",
      reason ? `· ${reason}` : "",
    ]
      .filter(Boolean)
      .join(" ");
    body.append(
      tag(`<tr>
        <td data-sort="${escapeHtml(row.label)}">${modelName(view, row.key, row.label)}${roleChips(snap.current, view.tiers, row.key)}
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

/* LiveNerf: one independent drift series for one model, as one attributed line. A note beside
   the archived drift table — it vetoes nothing. */
export function renderLiveNerf(snap) {
  const { view } = snap;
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
  note.innerHTML = notesHtml([
    [
      `${live.label} through Claude Code`,
      `<a href="${escapeHtml(live.url)}" target="_blank" rel="noopener">LiveNerf</a> (${escapeHtml(live.license)}): ` +
        `${verdict}; latest window ${escapeHtml(span)}: ${escapeHtml(delta)} against launch week.`,
    ],
    [
      "What it measures",
      "Knowledge and reasoning questions (GPQA, MMLU-Pro, competition math), not coding, through a Claude Max " +
        "subscription, not Copilot. Its table publishes no effort. A note only: it changes no pick.",
    ],
  ]);
}

/* ---------- Method, and the archive line in the footer ---------- */

/* One rule per card: what it decides in a sentence, and the whole rule in its fold. The numbers a
   rule turns on stand once, in the strip above. */
function methodCard(id, title, lead, more) {
  return `<section class="method-card">
    <h3>${title}</h3>
    ${lead}
    <details class="fold" data-keep="${id}"><summary>The whole rule</summary>${more.filter(Boolean).map((p) => `<p>${p}</p>`).join("")}</details>
  </section>`;
}

const rolePoint = (accent, name, text) =>
  `<li><i style="background:var(--${accent})"></i><b>${name}</b> ${text}</li>`;

export function renderMethod(snap) {
  const { view } = snap;
  const method = $("#method");
  const archived = driftArchive(view);
  const personal = isPersonal(view);
  const { thresholds, assumptions } = view;
  const point = `$${thresholds.fair_usd_per_pp.toFixed(2)}`;
  const bar = `${Math.round(assumptions.subagent_bar * 100)}%`;
  // Personal has no monthly credit shares, so it has no split to name.
  const shares = personal
    ? null
    : ["architect", "worker"].map((id) => Math.round(assumptions.budget_shares[id] * 100)).join("/");
  const limits = (view.patience || []).filter((p) => p.worker !== null);
  const disabled = (view.disabled_by_config || []).join(", ");

  const facts = [
    [`v${view.benchmark_version || "?"}`, "Intelligence Index behind every score"],
    ...(shares === null ? [] : [[shares, "the base day, architect and worker"]]),
    [point, "the most one more point may cost"],
    [bar, "of the agentic leader: the subagent's bar"],
    [limits.map((p) => ceilingText(p.worker)).join(" / "), `a task: ${limits.map((p) => p.label).join(" and ")}`],
    personal
      ? [`${num(view.grace_hours)} h`, "a plan's evidence stays valid"]
      : [`$${view.credit_usd.toFixed(2)}`, view.credit_usd_verified ? "one AI credit, read today" : "one AI credit, assumed today"],
  ];

  const drift = view.drift_live
    ? `Drift comes from AI Stupid Level and acts as a veto rather than another number in an average: a model on the way
       down loses to a comparable model that is holding steady.`
    : `Drift came from AI Stupid Level and acted as a veto: a model on the way down lost to a comparable model that held
       steady. The veto is off — no drift score moves a pick.${
         archived
           ? ` AI Stupid Level stopped on ${escapeHtml(archived.retired_on)}, when ${escapeHtml(archived.retired_reason)};
              Archived drift, below, keeps its last reading with its date.`
           : " This archive holds no reading of it."
       }`;

  const open = [...method.querySelectorAll("details[open]")].map((fold) => fold.dataset.keep);
  method.innerHTML = `
    <div class="panel-intro">
      <p>Each role takes the best measured variant that its rule allows. Every number belongs to a model
        <b>at a named effort</b>.</p>
      <p>A source that cannot be read keeps its last good reading, with its age. A time nobody measured
        shows as a lower bound, marked “≥”, or not at all.</p>
    </div>
    <dl class="facts">${facts.map(([value, what]) => `<div><dt>${escapeHtml(what)}</dt><dd>${escapeHtml(value)}</dd></div>`).join("")}</dl>
    <div class="method-grid">
      ${methodCard(
        "roles",
        "How a role is picked",
        `<ul>
          ${rolePoint("violet", "Architect", personal ? "The highest Intelligence among the included variants." : "The best model its share of the day affords.")}
          ${rolePoint("cyan", "Worker", "Climbs the value ladder while the next point is worth its price.")}
          ${rolePoint("sky", "Subagent", "The cheapest variant over the agentic bar, then up by the same price rule.")}
        </ul>`,
        [
          personal
            ? `There are no monthly credit shares. The worker climbs within patience while a point costs at most ${point},
               and never scores or costs more than the architect. Pause any plan in the Subscriptions switch to
               recompute every role without it; this browser remembers the choice.`
            : `The architect and the worker are sized on a small base day inside the tier, split ${shares}. The worker
               climbs while a point costs at most ${point}, and never scores or costs more than the architect. The rest of
               the tier's daily credits is shown as throughput: more runs, not dearer models.`,
          `For mechanical work the worker's card names a quicker effort of the same model — one that takes half the time
           or less.`,
          `The subagent is what the architect hands a sub-task to and does not watch, so it is chosen on Artificial
           Analysis's agentic evaluations rather than the Intelligence Index: AutomationBench (multi-step work across
           tools and APIs) and ${escapeHtml(terminalBenchLabel(view))} (agentic coding in a terminal), averaged. It
           starts at the cheapest model that reaches ${bar} of the agentic leader and climbs while an agentic point
           costs at most ${point}. Both evaluations run in Artificial Analysis's own agent harness; its cost and time
           per task still come from the Intelligence Index runs.`,
        ]
      )}
      ${methodCard(
        "patience",
        "How long a task may take",
        `<p>The limit holds for the worker and the subagent. They are the loops, so one slow loop makes the whole session
          slow. The architect plans once and is never on this clock.</p>`,
        [
          `The time is Artificial Analysis's time per index task, reasoning included:
           ${escapeHtml((view.patience || []).map((p) => (p.worker === null ? `${p.label} (no limit)` : `${p.label} (${ceilingText(p.worker)})`)).join(", "))}.`,
          `A variant nobody has timed cannot take a loop role while a limit is set — nothing says it keeps to it — and
           the card names it; at Any pace it competes. An untimed effort is held to the time of a lower effort of the
           same model when that one was timed.`,
        ]
      )}
      ${methodCard(
        "board",
        "Which models are on the board",
        personal
          ? `<p>Only a variant that a plan includes, at an effort its own client documents.</p>`
          : `<p>Only models we can start: sold on GitHub's Copilot pricing page, and not switched off by this
             organisation.</p>`,
        personal
          ? [
              `Eligibility comes from public documentation for each plan's native client (ChatGPT Plus · Codex CLI, Claude
               Pro · Claude Code, Paid Google AI Pro · Antigravity CLI). Unconfirmed efforts show as Check effort and
               pay-as-you-go extras (such as Fable on Pro) show as Extra charge. Verified evidence stays valid for
               ${num(view.grace_hours)} hours after a successful check.`,
            ]
          : [
              `Switched off here: ${escapeHtml(disabled || "none")}.`,
              `A model Artificial Analysis has scored but not yet priced is shown but never planned. Anything else is
               collected and archived, but never recommended — the switch above the verdict opens the full board so the
               cost of that restriction stays visible.`,
            ]
      )}
      ${methodCard(
        "sources",
        "Where the numbers come from",
        `<p>Intelligence, cost and time per task come from Artificial Analysis, all from the same runs, at the effort named
          on the card.</p>`,
        [
          `${escapeHtml(frontierCodeLabel(view))} — Artificial Analysis's coding evaluation of changes a maintainer would
           merge — is shown on every card and in All models as coding context, at the same effort as the other numbers.
           No role is chosen on it, and it changes no pick; “not run” means the variant has no score at that effort.`,
          drift,
        ]
      )}
      ${methodCard(
        "cost",
        "What a task costs",
        personal
          ? `<p>Artificial Analysis's pay-per-token USD: a benchmark cost, not what a subscription bills.</p>`
          : `<p>Artificial Analysis's cost of one index task, converted into AI credits at GitHub's own rate.</p>`,
        personal
          ? [
              `The cost per Intelligence Index task and per coding agent run are shown separately. Neither is converted
               into Copilot credits and neither measures remaining subscription quota.`,
            ]
          : [
              `1 AI credit = $${view.credit_usd.toFixed(2)}, ${
                view.credit_usd_verified ? "read today from" : "assumed — not readable today in"
              } GitHub's pricing page${view.credit_usd_quote ? `: <i>“${escapeHtml(view.credit_usd_quote)}”</i>` : "."}`,
            ]
      )}
      ${methodCard(
        "agents",
        "What Coding agents adds",
        `<p>The same models inside a real coding agent, one row per harness, model and effort. Context: no pick is made
          from it.</p>`,
        [
          `Artificial Analysis's Coding Agent Index runs a model inside Codex, Claude Code, Antigravity CLI, Copilot CLI
           and others, on three agentic evaluations. Each card names its pick's run, or the nearest effort of the same
           model that was run, with its harness; nothing is estimated.`,
          `Its minutes are the wall time of a whole run, a longer clock than the loop patience is set on. Claude Code rows
           ran with its default fallback: a share of attempts refused for safety was finished by another model, shown as
           Fallback.`,
        ]
      )}
    </div>`;
  open.forEach((id) => method.querySelector(`[data-keep="${CSS.escape(id)}"]`)?.setAttribute("open", ""));

  const archive = view.archive;
  $("#archive").innerHTML = `<p class="mono" style="font-size:.75rem;letter-spacing:.1em">
      ARCHIVE: ${archive.snapshots} SNAPSHOTS · ${num(archive.observations)} READINGS · SINCE ${escapeHtml(
    (archive.since || "").slice(0, 16).replace("T", " ")
  )} · ${(archive.db_bytes / 1024).toFixed(0)} KB</p>`;
}
