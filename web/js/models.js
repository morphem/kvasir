/* All models: score, price and time in one table, one row per variant, filtered by the minutes
   per task you will accept. Each row we can start can be pinned, or compared with the pinned
   one — the comparison opens on the Map, beside the selected variant's detail.

   The time filter uses the same ceilings as the patience switch, so the two speak one
   vocabulary. */

import {
  EFFORT_NAMES, EFFORT_RANK, agentic, clockTicks, clockX, credits, firstAnswer, frontierCodeLabel, idx, isPersonal, loopMinutes,
  secs, taskCost, terminalBenchLabel, timeText, timing, usd,
} from "./format.js";
import { $, bar, escapeHtml, makeSortable, notesHtml, roleChips, tag } from "./dom.js";
import { modelName } from "./links.js";
import { candidateId, findCandidate } from "./view.js";

let actions = {};

export function initModels(callbacks) {
  actions = callbacks;
  $("#wait-filter").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-limit]");
    if (!button) return;
    const raw = button.getAttribute("data-limit");
    actions.setWaitFilter(raw === "" ? null : Number(raw));
  });
  $("#models tbody").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-pin]");
    if (!button) return;
    const act = button.dataset.pin;
    if (act === "pin") actions.pin(button.dataset.id, { from: "models" });
    else if (act === "unpin") actions.unpin({ from: "models" });
    else if (act === "compare") actions.compareWith(button.dataset.id, { from: "models" });
  });
}

export function renderWaitFilter(snap) {
  const box = $("#wait-filter");
  if (!box) return;
  box.innerHTML = [null, ...clockTicks(snap.view)]
    .map(
      (limit) =>
        `<button type="button" class="toggle" data-limit="${limit ?? ""}" aria-pressed="${snap.waitFilter === limit}">${
          limit === null ? "Any time" : `≤ ${limit} min`
        }</button>`
    )
    .join("");
}

/* Pin, Pinned, or Compare with the pinned one. Only for variants on the board. */
function pinButton(snap, candidate, pinned) {
  const id = candidateId(candidate);
  if (!pinned) {
    return `<button type="button" class="pin-btn" data-pin="pin" data-id="${escapeHtml(id)}" aria-pressed="false"
      aria-label="${escapeHtml(`Pin ${candidate.label} for comparison`)}">Pin</button>`;
  }
  if (candidateId(pinned) === id) {
    return `<button type="button" class="pin-btn" data-pin="unpin" aria-pressed="true"
      aria-label="${escapeHtml(`${candidate.label} is pinned; unpin`)}">Pinned</button>`;
  }
  return `<button type="button" class="pin-btn" data-pin="compare" data-id="${escapeHtml(id)}"
    aria-label="${escapeHtml(`Compare ${candidate.label} with ${pinned.label}`)}">Compare</button>`;
}

/* The effort sentence, from today's numbers: the worker's model at its lowest and highest timed
   effort. A lower bound is not a measurement, so it is never quoted here. */
function renderEffortLead(snap) {
  const box = $("#models-lead");
  if (!box) return;
  const { view } = snap;
  const pick = snap.current?.roles?.worker?.pick;
  const timed = view.candidates
    .filter((c) => pick && c.key === pick.key && loopMinutes(c) && !timing(c).floor)
    .sort((a, b) => EFFORT_RANK[a.effort] - EFFORT_RANK[b.effort]);
  const [low, high] = [timed[0], timed.at(-1)];
  box.textContent =
    timed.length > 1
      ? `The same model is a different tool at a different effort: ${pick.label.split(" · ")[0]} takes ` +
        `${timeText(low, snap.ceilings)} a task at ${low.effort_label} and ${timeText(high, snap.ceilings)} at ${high.effort_label}.`
      : "The same model is a different tool at a different effort.";
}

export function renderModels(snap) {
  const { view } = snap;
  const body = $("#models tbody");
  if (!body) return;
  renderEffortLead(snap);
  body.innerHTML = "";
  const ceilings = snap.ceilings;
  const personal = isPersonal(view);
  const pinned = findCandidate(view, snap.pinned);
  const costHead = $("#models-cost");
  costHead.textContent = personal ? "AA $ / task" : "Credits / task";
  costHead.title = personal
    ? "Artificial Analysis's cost of one Intelligence Index task — a benchmark cost, not a subscription bill"
    : "AI credits for one Intelligence Index task";
  const priceHead = $("#models-price");
  priceHead.textContent = personal ? "Plan status" : "Copilot $ / 1M";
  priceHead.title = personal
    ? "Included, Check effort, Extra charge, Unavailable or Unknown — and the plan"
    : "Copilot price per million input / output tokens";
  // Violet is a gap: here, a loop past the patience limit. Inside it the bar is only a length.
  const limit = ((view.patience || []).find((p) => p.id === snap.patience) || {}).worker ?? null;
  const onBoard = new Set(view.candidates.map(candidateId));

  // The models switched off for us, and the ones nobody has scored, are listed only when the
  // switch above the verdict opens the full board: by default the table is what you can start.
  const rows = [...view.candidates, ...(snap.showAll ? view.excluded || [] : [])].filter((candidate) => {
    if (snap.waitFilter === null) return true;
    // Seconds, as the patience rule compares them: 182 s is not within 3 minutes.
    const seconds = timing(candidate).seconds;
    return seconds !== null && seconds <= snap.waitFilter * 60;
  });

  rows.forEach((candidate) => {
    const label = escapeHtml(candidate.label);
    const availability = candidate.available === false ? "off" : "";
    const focus = candidate.key === snap.requestedKey ? " row-focus" : "";
    const minutes = loopMinutes(candidate);
    const floor = candidate.speed && candidate.speed.task_minutes_floor_from;
    const first = firstAnswer(candidate);
    const cost = taskCost(candidate, view);
    const speed = candidate.speed || {};
    const copilot = candidate.copilot;
    const route = candidate.personal;
    const routeText = route
      ? `${(view.statuses || {})[route.status] || route.status}${route.plan_label ? ` · ${route.plan_label.split(" · ")[0]}` : ""}`
      : "";
    // A loop under two minutes keeps you in the flow; past six you have gone to do something else.
    const feel = !minutes ? "" : minutes < 2 ? "stay in the flow" : minutes <= 6 ? "a coffee" : "come back later";
    const marks = [
      candidate.available === false ? candidate.unavailable_reason : "",
      candidate.deprecated ? "deprecated on AA" : "",
    ].filter(Boolean);
    const pin = onBoard.has(candidateId(candidate)) ? pinButton(snap, candidate, pinned) : "";
    body.append(
      tag(`<tr class="${availability}${focus}">
        <td data-sort="${label}">${modelName(view, candidate.key, candidate.label)}${roleChips(
          snap.current, view.tiers, candidate.key, candidate.effort
        )}${
          marks.length ? `<span class="dim" style="font-size:.75rem"> · ${escapeHtml(marks.join(" · "))}</span>` : ""
        }${pin}</td>
        <td class="num" data-sort="${candidate.score ?? ""}">${idx(candidate.score)}</td>
        <td class="num dim" data-sort="${agentic(candidate) ?? ""}">${idx(agentic(candidate))}</td>
        <td class="num dim" data-sort="${candidate.frontiercode ?? ""}">${idx(candidate.frontiercode)}</td>
        <td class="num" data-sort="${cost.value ?? ""}">${
          cost.value === null ? '<span class="dim" title="Artificial Analysis has not priced it">not priced</span>' : cost.text
        }</td>
        <td class="num" data-sort="${minutes ?? ""}" ${
          floor ? `title="Not timed — ${escapeHtml(EFFORT_NAMES[floor] || floor)} already takes this long"` : ""
        }>${timeText(candidate, ceilings)}</td>
        <td class="wait-cell" data-nosort>${
          minutes
            ? `${bar(clockX(minutes), limit !== null && timing(candidate).seconds > limit * 60 ? "violet-fill" : "dim-fill")}<span class="dim feel">${feel}</span>`
            : '<span class="dim feel">not timed</span>'
        }</td>
        <td class="num dim" data-sort="${first ?? ""}">${secs(first)}</td>
        <td class="num" data-sort="${speed.tokens_per_second ?? ""}">${
          speed.tokens_per_second ? Math.round(speed.tokens_per_second) : "—"
        }</td>
        ${
          personal
            ? `<td data-sort="${escapeHtml(routeText)}">${routeText ? escapeHtml(routeText) : "—"}</td>`
            : `<td class="num" data-sort="${copilot ? copilot.output_usd : ""}">${
                copilot ? `$${copilot.input_usd} / $${copilot.output_usd}` : "—"
              }</td>`
        }
      </tr>`)
    );
  });

  // Sold by GitHub, but nobody has scored it at a named effort: its price is a fact, its
  // quality is not known. Only shown while no time filter is on — it has no time to filter.
  if (snap.waitFilter === null && snap.showAll && !personal) {
    (view.copilot_only || []).forEach((model) => {
      body.append(
        tag(`<tr class="off${model.key === snap.requestedKey ? " row-focus" : ""}">
          <td data-sort="${escapeHtml(model.label)}">${modelName(view, model.key, model.label)}
            <span class="dim" style="font-size:.75rem"> · not scored at a named effort</span></td>
          <td class="num" data-sort="">—</td><td class="num" data-sort="">—</td><td class="num" data-sort="">—</td>
          <td class="num" data-sort="">—</td><td class="num" data-sort="">—</td><td></td>
          <td class="num" data-sort="">—</td><td class="num" data-sort="">—</td>
          <td class="num" data-sort="${model.output_usd ?? ""}">$${model.input_usd} / $${model.output_usd}</td>
        </tr>`)
      );
    });
  }

  const note = $("#models-note");
  if (note) {
    const timed = rows.filter((c) => loopMinutes(c) !== null && loopMinutes(c) !== undefined).length;
    note.innerHTML = notesHtml([
      [
        "This table",
        `${rows.length} variants${snap.waitFilter === null ? "" : ` finish a task within ${snap.waitFilter} min`}; ` +
          `${timed} of them with a measured time per task. Pin a variant, then Compare another: the two open side by ` +
          "side on the Map." +
          (snap.showAll
            ? ""
            : personal
            ? " Plan models at an undocumented effort, billed extra or deprecated on AA appear with “Show excluded models for comparison”."
            : " Models switched off for us, or never scored, appear with the full board."),
      ],
      [
        "Where the numbers come from",
        `Artificial Analysis, run on their own hardware${
          personal ? ". The plan status comes from each plan's public documents." : ", except the Copilot price."
        }`,
      ],
      [
        "Time per task",
        "Decode time with reasoning included. “≥” marks an effort nobody timed, shown at the time its slower-thinking " +
          "sibling below already takes. A model with no time at all is not slow — nobody has timed it. A violet bar is " +
          "past the time limit above.",
      ],
      [
        "Agentic and FrontierCode",
        `Agentic is the mean of AutomationBench and ${escapeHtml(terminalBenchLabel(view))} — what the subagent is chosen ` +
          `on. ${escapeHtml(frontierCodeLabel(view))} (changes a maintainer would merge) is context; no pick is made from it.`,
      ],
    ]);
  }
  $("#models-agentic").title = `Mean of AutomationBench and ${terminalBenchLabel(view)} — what the subagent is chosen on`;
  $("#models-frontiercode").title = `${frontierCodeLabel(view)}: changes a maintainer would merge — coding context only, no pick is made from it`;
  makeSortable("models", { index: 1, dir: -1 });
  renderCodingAlternative(snap);
}

/* EXP-01 option D: coding context for the selected worker, read from the server's comparison.
   A variant inside the worker's own bounds (enabled, sold, priced, share, patience, under the
   architect) that scores higher on FrontierCode-AA at no higher cost per task. It is shown, never
   picked: the roles stay on the Intelligence Index and the agentic score. */
function renderCodingAlternative(snap) {
  const box = $("#coding-alt");
  if (!box) return;
  const { view } = snap;
  const slot = snap.current && snap.current.roles && snap.current.roles.worker;
  const alt = slot && slot.pick ? slot.coding_alternative : null;
  box.hidden = !alt;
  if (!alt) return;
  const label = escapeHtml(alt.version || frontierCodeLabel(view));
  const personal = isPersonal(view);
  const side = (c) =>
    `${modelName(view, c.key, c.label)} — ${idx(c.frontiercode)}, ${
      personal ? `${usd(c.cost_usd)} AA $` : `${credits(c.per_task_credits)} credits`
    } and ` +
    `${escapeHtml(timeText(c, snap.ceilings))} a task`;
  const lead = `<span class="eyebrow">Coding alternative · today's worker</span> `;
  if (alt.status === "found") {
    const quicker =
      alt.faster === true
        ? " It is also quicker per task, both times measured."
        : alt.faster === null
        ? " One of the two times is a lower bound, so nothing is said about which is quicker."
        : "";
    box.innerHTML =
      lead +
      `On ${label}, ${side(alt.alternative)} against the worker's ${side(alt.pick)}. ` +
      `It keeps to the worker's own bounds: ${
        personal ? "an included route, priced" : "enabled for us, sold and priced, inside its share"
      }, within patience, at or under the architect.${quicker} Context only: the worker is chosen on the Intelligence Index.`;
  } else if (alt.status === "none") {
    box.innerHTML =
      lead +
      `Nothing within the worker's bounds scores higher on ${label} than ${side(alt.pick)}, for no more ` +
      (personal ? "per AA task." : "credits a task.");
  } else if (alt.status === "unscored") {
    box.innerHTML = lead + `${escapeHtml(slot.pick.label)} has no ${label} score at this effort, so no coding comparison is made.`;
  } else {
    box.innerHTML = lead + "This reading does not say which FrontierCode version it scored, so no coding comparison is made.";
  }
}
