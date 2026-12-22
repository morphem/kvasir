/* The Coding agents panel.

   A row is a harness + model + effort. By default: for each variant we can start, its best
   harness, plus every Copilot CLI row of a model we can start; the switch above the verdict
   opens every row that names one model at one effort. Rows that name no single model at one
   effort are listed by name only. */

import { credits, dayMonth, idx, isPersonal, minutesText, num, percent, usd } from "./format.js";
import { $, escapeHtml, makeSortable, notesHtml, roleChips, tag } from "./dom.js";
import { modelName, renderBifrostLink } from "./links.js";

const AGENT_COMPONENTS = ["frontiercode", "terminal_bench", "swe_atlas_qna"];
const COMPONENT_HEADS = {
  frontiercode: ["FrontierCode", "changes a maintainer would merge"],
  terminal_bench: ["Terminal", "agentic coding in a terminal, run inside the harness"],
  swe_atlas_qna: ["Repo Q&A", "questions about a repository"],
};

/* The three component columns follow the reading: their names and versions come from the
   snapshot (`components`), in the page's fixed order. An older snapshot without them keeps the
   static headers. The <th> elements stay, so the sort handlers bound to them survive. */
function renderComponentHeads(components) {
  const heads = [...document.querySelectorAll("#agents th[data-component]")];
  const byKey = Object.fromEntries((components || []).map((c) => [c.key, c]));
  const keys = [
    ...AGENT_COMPONENTS.filter((key) => byKey[key]),
    ...Object.keys(byKey).filter((key) => !AGENT_COMPONENTS.includes(key)),
  ];
  if (keys.length !== heads.length) return AGENT_COMPONENTS;
  keys.forEach((key, i) => {
    const [short, what] = COMPONENT_HEADS[key] || [byKey[key].name || key, ""];
    heads[i].textContent = short;
    heads[i].title = `${byKey[key].name || short}${what ? `: ${what}` : ""}`;
  });
  return keys;
}

function harnessChip(row) {
  return row.copilot_harness
    ? `<span class="tier-chip cyan" title="Made by GitHub: this exact setup runs in Copilot">${escapeHtml(row.harness_label)}</span>`
    : `<span class="tier-chip dim" title="Context: Copilot does not run this harness">${escapeHtml(row.harness_label)}</span>`;
}

const ordinal = (n) =>
  `${n}${n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd" : n % 10 === 3 && n !== 13 ? "rd" : "th"}`;

export function renderAgents(snap) {
  const { view } = snap;
  const agents = view.coding_agents;
  const body = $("#agents tbody");
  if (!body) return;
  body.innerHTML = "";
  const source = (view.sources || {})["aa-agents"] || {};
  const version = agents && agents.benchmark_version ? ` v${agents.benchmark_version}` : "";
  $("#agents-eyebrow").textContent =
    `Artificial Analysis · Coding Agent Index${version}` + (agents && agents.as_of ? ` · data of ${dayMonth(agents.as_of)}` : "");

  const top = $("#agents-top");
  if (!agents) {
    top.textContent = source.last_error
      ? `Not read yet: ${source.last_error}`
      : "Not read yet — the first reading arrives with the next collection round.";
    ["#agents-version-note", "#agents-notes", "#agents-unidentified"].forEach((sel) => ($(sel).hidden = true));
    $("#agents-caption").textContent = "";
    return;
  }

  const personal = isPersonal(view);
  const costHead = $("#agents-cost");
  if (costHead) {
    costHead.textContent = personal ? "AA $ / run" : "Credits / run";
    costHead.title = personal
      ? "Artificial Analysis benchmark cost (USD) for one coding agent run"
      : "AI credits for one run, from Artificial Analysis's pay-per-token cost";
  }

  const best = agents.top;
  const fallback = (r) =>
    r.fallback_rate === null || r.fallback_rate === undefined ? "" : ` · fallback ${percent(r.fallback_rate)}`;
  const bestCost = best
    ? personal
      ? `<b>${escapeHtml(usd(best.cost_usd))}</b>`
      : `<b>${credits(best.per_run_credits)}</b> credits`
    : "";
  top.innerHTML = best
    ? `<b>Highest measured run for an enabled model:</b> ${modelName(view, best.key, best.label)} in ${escapeHtml(best.harness_label)} — <b>${idx(best.score)}</b> on the index · ` +
      `${bestCost} · <b>${escapeHtml(minutesText(best.wall_minutes))}</b> a run` +
      `${fallback(best)}.` +
      (personal || best.copilot_harness
        ? ""
        : ` <span class="dim">The model is in Copilot; ${escapeHtml(best.harness_label)} is its maker's harness, not Copilot's.</span>`)
    : agents.availability_known === false
    ? personal
      ? "Waiting for the subscription documents: until at least one plan is verified, no run is named."
      : "Waiting for GitHub Copilot's model list: until it is read, no run is named as one we can start."
    : "No model we can start has a row on the Coding Agent Index.";
  renderBifrostLink($("#agents-compare"), personal ? null : best);

  // Six weeks after a version change, as for the Intelligence Index: scores either side of the
  // date are not the same measurement.
  const note = $("#agents-version-note");
  const history = agents.version_history || [];
  note.hidden = true;
  if (history.length >= 2) {
    const current = history[history.length - 1];
    const previous = history[history.length - 2];
    const since = new Date(current.first_seen);
    if ((Date.now() - since.getTime()) / 86400000 <= 45) {
      note.hidden = false;
      note.textContent =
        `Coding Agent Index v${current.version} replaced v${previous.version} on ${dayMonth(current.first_seen)} — ` +
        "scores either side of that date are not the same measurement.";
    }
  }

  const spread = agents.harness_spread;
  $("#agents-notes").hidden = false;
  $("#agents-notes").innerHTML = notesHtml([
    [
      "A row",
      "A harness, a model and an effort, scored on three agentic evaluations with equal weight.",
    ],
    [
      personal ? "Cost and minutes" : "Credits and minutes",
      "For one run, measured in the same runs as the score. The minutes are wall time: a longer clock than the loop the " +
        "patience setting uses, so the two are never compared.",
    ],
    [
      "Fallback",
      "The share of attempts a safety refusal handed to another model to finish.",
    ],
    [
      "The harness matters",
      spread
        ? `${escapeHtml(spread.label)} scores ${idx(spread.min)}–${idx(spread.max)} across ${spread.harnesses} harnesses ` +
          `at the same effort; ${escapeHtml(spread.copilot_label)} is ${ordinal(spread.copilot_rank)} at ` +
          `${idx(spread.copilot_score)}. Only the ${escapeHtml(spread.copilot_label)} rows are a setup you can run as it ` +
          "is; the others show what the model does in its maker's harness."
        : "",
    ],
  ]);

  const componentKeys = renderComponentHeads(agents.components);
  agents.rows.forEach((row) => {
    const off = row.available === false;
    const components = componentKeys.map((key) => (row.components || {})[key]);
    body.append(
      tag(`<tr class="${off ? "off" : ""}">
        <td data-sort="${escapeHtml(row.label)}">${modelName(view, row.key, row.label)}${roleChips(snap.current, view.tiers, row.key, row.effort)}${
          off ? `<span class="dim reason"> · ${escapeHtml(row.unavailable_reason)}</span>` : ""
        }</td>
        <td data-sort="${escapeHtml(row.harness_label)}">${harnessChip(row)}</td>
        <td class="num" data-sort="${row.score ?? ""}"><b>${idx(row.score)}</b></td>
        ${components.map((v) => `<td class="num dim" data-sort="${v ?? ""}">${idx(v)}</td>`).join("")}
        <td class="num" data-sort="${personal ? (row.cost_usd ?? "") : (row.per_run_credits ?? "")}" ${
          row.cost_usd === null ? "" : `title="${escapeHtml(usd(row.cost_usd))} a run"`
        }>${
          personal
            ? row.cost_usd === null ? '<span class="dim">not priced</span>' : escapeHtml(usd(row.cost_usd))
            : row.per_run_credits === null ? '<span class="dim">not priced</span>' : credits(row.per_run_credits)
        }</td>
        <td class="num" data-sort="${row.wall_minutes ?? ""}">${escapeHtml(minutesText(row.wall_minutes))}</td>
        <td class="num dim" data-sort="${row.steps ?? ""}">${num(row.steps)}</td>
        <td class="num dim" data-sort="${row.fallback_rate ?? ""}">${percent(row.fallback_rate)}</td>
      </tr>`)
    );
  });

  $("#agents-caption").textContent = snap.showAll
    ? `${agents.rows.length} rows that name one model at one effort; models outside this view are dimmed.`
    : personal
    ? `${agents.rows.length} rows: for each included Personal variant, its best measured harness (${agents.named_count} with the full board).`
    : `${agents.rows.length} rows: for each model and effort we can start, its best harness, and every ` +
      `Copilot CLI row (${agents.named_count} with the full board).`;

  const unnamed = $("#agents-unidentified");
  unnamed.hidden = !agents.unidentified.length;
  $("#agents-unidentified-title").textContent = `${agents.unidentified.length} rows not shown`;
  $("#agents-unidentified-list").textContent =
    `The source names no single model at one effort: ${agents.unidentified.join(", ")}. Archived all the same.`;
  makeSortable("agents", { index: 2, dir: -1 });
}
