# Proposal: the Coding Agent Index on Kvasir

Status: proposal, 2026-12-01. Nothing here is built. Owner decisions are marked **[owner]**.
Mockup: [`coding-agent-index-mockup.html`](coding-agent-index-mockup.html). Open it from this
folder. It links `../../web/style.css`, so it shows the real tokens in dark and light.

Source: Artificial Analysis Coding Agent Index v2.1
(<https://artificialanalysis.ai/agents/coding-agents>, methodology
<https://artificialanalysis.ai/methodology/coding-agents-benchmarking>). All figures below come
from the copy saved on 2026-12-01 (`/tmp/aa_research/agents_coding-agents.*`) and from the live
`/api/view` of the same day.

## Summary

- The page carries **68 rows** in one RSC array, `benchmarkRows`. A row is **harness + model +
  effort**. Every row has a score, cost per run, wall time per run, steps, tokens, cache hit rate,
  per-benchmark scores and safety counts.
- The model joins `naming.py` **by rule**: `model_key(model.release.shortName)` plus
  `model.effort.slug`. No alias is necessary. 62 of 68 rows have a model and an effort. 6 rows do
  not, and they must never be shown.
- 16 of the board's (model, effort) variants have a row. The Copilot harness (**Copilot CLI**) has
  only 2 rows, GPT-6 Luna · Max and GLM-5.3-Flash · Max. Both are harness-comparison runs.
- Recommendation: a new section tab **"Coding agents"** with one table, plus **one line on the
  subagent card**. Phase 1 makes no change to the picks.
- Two findings for the logic. (1) The cost of an agent run is close to the cost of an
  Intelligence Index task: the median is 1.34×. (2) The wall time of an agent run is **2× the
  loop time** that patience uses (range 1–5×). Haiku 5.5 is the outlier: 5.5× the cost and 5×
  the time.

## 1. What the RSC payload carries

**Where.** The data is in the `self.__next_f.push([1,"…"])` stream of the HTML, as on the
leaderboard. Reassemble it with the existing `_payload()`. The full table is the value of
`"benchmarkRows":[…]`, with 68 rows. A second array, `"rows":[…]`, holds 8 rows for the
headline cards. Ignore it. Each row starts with `{"id":"<32 hex>","isDefault":…`.

**Index version.** The string `Coding Agent Index v2.1` is **only in the server-rendered HTML
text**, not in the RSC stream. Read it from the raw HTML with
`Coding Agent Index v(\d+(?:\.\d+)?)`, as `_VERSION` does today. The rows also name their
components, in `evals[].datasetIndexName` / `refDatasetName` (`frontiercode-v2.0`,
`terminal-bench-v4` with a sha256 digest, `swe-atlas-qna`). Use them as a second fingerprint.
`versions.*.version = "2.5.1"` is the runner version, not the index version.

**Fields of a row** (verified on all 68 rows):

| Field | Meaning | Use |
|---|---|---|
| `id` | 32-hex agent-variant id (not the Intelligence Index UUID) | dedup key |
| `agentSlug`, `display.agent`, `agentCreator.slug` | harness: `copilot-cli` / "GitHub Copilot" / `github` | harness; Copilot test = `agentCreator.slug == "github"` |
| `model.release.shortName` | "GPT-6.2 Sol", "Claude Opus 5.5" | `model_key()` |
| `model.effort.slug` / `.level` | `low`…`max` / 20…60 | effort |
| `model.isReasoning` | bool | as in the AA collector |
| `isRouter`, `variantOf`, `isUnavailable` | router (two models), variant, withdrawn | exclude router; unavailable = unpriced |
| `indexScore` (= `mean.reward`) | 0–1 | score × 100 |
| `evals[]` | per benchmark: `mean.reward`, `weight`, `safety`, `rewardHacking` (per-benchmark only, `null` for SWE-Atlas) | components |
| `mean.costUsd` | pay-per-token cost per task, USD | `cost_uusd` |
| `mean.agentWallTimeSec` | wall time per task | `wall_seconds` |
| `mean.steps`, `inputTokens`, `outputTokens`, `cacheTokens`, `cacheHitRate`, `totalTokens` | per task | archive; show steps |
| `safety.rate`, `refusedAttemptCount`, `fallbackAttemptCount`, `hardStopAttemptCount` | refusals, index-weighted | show the fallback share |
| `sums.costUsd`, `percentiles.costUsd/totalTokens` | spread | archive only |
| `evals[].rewardHacking.materializedAt` | source timestamp (`2026-12-01T03:29:54Z`, one value) | "as of" |

**Harnesses (17 slugs).** codex 15, claude-code 13, muse-code 6, mistral-vibe 4, antigravity-cli 4,
opencode 3, kimi-code-cli 3, grok-build 3, deepseek-harness 3, zcode 2, pi 2, devin-cli 2,
**copilot-cli 2**, qwen-code 2, mini-swe-agent 2, mirror 1, devin-fusion-cli 1. Two slugs have
two spellings of `agentName` ("Copilot CLI" / "GitHub Copilot CLI", "Opencode" / "OpenCode").
Key on `agentSlug`, never on the name.

**Identity.** A row has **no model slug and no release slug**, only `release.shortName`.
`model_key()` folds all 62 named rows correctly ("Claude Fable 5.2" → `fable-5.2`, "GLM-5.3-Flash"
→ `glm-5.3-flash`). The effort comes from `effort.slug`, as in `_effort()`. These 6 rows have no
usable identity:

- `model: null`: Devin CLI – GPT-6 Luna (Max), Devin CLI – GLM-5.3-Flash. The display name says
  "Max", but identity never comes from a display name.
- `isRouter: true`: Devin Fusion CLI – "Claude Opus 5.5 Max + GPT-6 Luna High". This is two models.
- Reasoning, but `effort: null`: Claude Code – Qwen3.8 Max, Claude Code – Step 5 Preview,
  Mirror – Beam 1.0.

Archive these rows. Never show them with numbers. The tab lists them by name.

**Five real rows** (score ×100; credits at the quoted $0.01):

| Harness | Model · effort | Index | FC / TB / QnA | Cost · credits | Wall min | Steps | Cache | Note |
|---|---|---|---|---|---|---|---|---|
| Copilot CLI (`github`) | GPT-6 Luna · Max | 21.1 | 20.8 / 11.1 / 31.5 | $0.16 · 16 | 26.6 | 220 | 0.94 | the only Copilot row of a model we sell |
| Codex | GPT-6.2 Sol · High | 47.5 | 38.3 / 53.5 / 50.5 | $0.76 · 76 | 10.6 | 42 | 0.94 | today's Balanced subagent |
| Claude Code | Opus 5.5 · Max | 58.2 | 44.0 / 64.6 / 65.9 | $12.61 · 1,261 | 65.3 | 159 | 0.95 | "Default Fallback": 77 of 966 attempts (8%) refused and finished by another model |
| Antigravity CLI | Gemini 4 Neon · Extra High | 58.6 | 43.0 / 65.2 / 67.7 | $6.86 · 686 | 30.5 | 177 | 0.95 | top of the index |
| Devin CLI | *(model: null)* "GPT-6 Luna (Max)" | 18.0 | — | $0.20 | 22.2 | 63 | 0.95 | no identity: archive, do not show |

Raw shape of one row (trimmed):

```json
{"id":"1a01cc82b1cc49d878a39abd10332271","agentSlug":"copilot-cli",
 "display":{"agent":"GitHub Copilot","model":"GLM-5.3-Flash (Max)"},
 "agentCreator":{"slug":"github","name":"GitHub"},
 "model":{"release":{"shortName":"GLM-5.3-Flash"},"name":"GLM-5.3-Flash (Max)",
          "isReasoning":true,"effort":{"slug":"max","label":"max","level":60}},
 "isRouter":false,"isUnavailable":false,"indexScore":0.351931796459216,
 "mean":{"reward":0.3519,"costUsd":0.4691,"agentWallTimeSec":4762.47,"steps":229.2,
         "inputTokens":13106434,"outputTokens":99895,"cacheTokens":12451112,
         "cacheHitRate":0.95,"totalTokens":13206329},
 "safety":{"attemptCount":966,"rate":0,"fallbackAttemptCount":0},
 "evals":[{"datasetIndexName":"frontiercode-v2.0","weight":0.333,"mean":{"reward":0.152}}, "…"]}
```

**Coverage against the board.** These variants have a row and are enabled for us: Gemini 4 Neon ·
xhigh, Carbon · high, Hydrogen · xhigh, Argon · high; GPT-6.2 Sol · low/medium/high/xhigh/max;
GPT-6.1 Sol · max; GPT-6.1 Terra · max; Opus 5.5 · max; Sonnet 5.5 · max; Haiku 5.5 · max;
Grok 4.7 · xhigh; GPT-6 Luna · max (13 harnesses). That is 16 of about 54 enabled variants. Most
models are run at one effort only, and Claude Code runs Anthropic models at Max only (Fable 5.2,
which is not enabled for us, is the exception).

**Agreement with what we have.** On the 16 shared variants, the Spearman rank correlation with
the Intelligence Index is 0.86, and with today's `agentic_score` it is 0.79. The index adds
information, but it does not contradict the board. Gemini 4 Argon · High is the largest
disagreement: agentic 67.3, Coding Agent Index 45.5.

**Harness effect.** At one model and one effort (GPT-6 Luna · Max), the score is 17.2–25.9 across
14 harnesses. For GLM-5.3-Flash · Max it is 27.8–38.9. Copilot CLI is 10th of 14 in both. The
harness moves a score about as much as one effort step does.

## 2. Where it goes on the page

**Recommended: a new section tab "Coding agents", between "Value ladder" and "All models", plus
one line on the subagent card.**

- **Tab.** It contains one lead paragraph, the version note (for six weeks after a change, as
  today), one "harness matters" sentence and one sortable table. Columns: Model · effort |
  Harness | Agent index | FrontierCode | Terminal | Repo Q&A | Credits / run | Min / run |
  Steps | Fallback. By default the table shows each (model, effort) we can start once, in its
  best harness, and also each Copilot CLI row (17 rows today). The global "Show models we cannot
  run" toggle opens all 62 rows, dimmed with their reason. The tab adds no new control.
- **Card line** (subagent only, in the card-text row, so the subgrid keeps its seven rows):
  "As a coding agent (Codex, Coding Agent Index v2.1): 47.5 · 76 credits · 10.6 min a run —
  about 2× the loop above." If there is no row at the picked effort, the line names the nearest
  effort of the same model, with its effort. If the model has no row, the line names the absence.
- **Harness chip.** A cyan `tier-chip` "Copilot CLI" means that you can run this exact setup. A dim
  chip with the harness name means context: the model is in Copilot, the harness is not. Copilot
  reachability is derived from `agentCreator.slug == "github"`. It is not a list.
- **Freshness.** The tab head shows its own age ("read 3 h ago"). The top strip stays at three
  chips while the verdict does not depend on this source. If phase 2 happens (§3), it gets a chip.
- **Not on the map.** The map plots one point per (model, effort). These rows are per harness,
  and their minutes are a different clock. If both were on one chart, the two times would look
  comparable, and they are not.

**Alternative (smaller):** no tab. Add one "Agent index" column to All models, with the best
harness's score for that (model, effort), and the card line. This adds less to the page, but it
loses the harness, the run time and the Copilot CLI comparison. Use it if the owner wants the
data only as a cross-check, and not as a section.

Invariants kept: every number has "Model · Effort" in the same row. Rows without an effort are
not shown. Availability comes from Copilot's pricing page plus `KVASIR_DISABLED_MODELS`
families, as for every other table. Colours are tokens only (sky = delegated is already the
subagent's colour, cyan = fits, dim = context).

## 3. Recommendation logic

**Phase 1 (recommended now): no change to any pick.** Reasons:

1. Coverage. 16 of about 54 enabled variants have a row. The Any-pace subagent (Gemini 4 Neon ·
   High) has none. A seat chosen on a scale that most of the candidates do not have is a filtered
   list, and the subagent rules forbid that.
2. Two scales in one ladder. A fallback to `agentic_score` for variants without a row mixes two
   units in one climb. The page never compares across versions or units.
3. Harness. The rows measure the maker's harness, but we run Copilot's harness. The one direct
   comparison puts Copilot CLI 10th of 14.
4. Volatility. The index had 7 versions from May to November 2026 (v1.0 → v2.1), about one each
   month.

**Phase 2 options [owner]:**

- **A. The index as the subagent's score, all or nothing.** For a plan, use the Coding Agent Index
  in place of `agentic_score` only when **every** enabled, priced variant within the patience
  ceiling has a row at the current index version. If not, use `agentic_score` and say so. Today
  no plan meets this condition. The rule is honest, but it may never be true.
- **B. The run clock for the delegated seat.** The patience ceilings (3 / 6 min) measure the
  Intelligence Index loop. A delegated run lasts about 2× that (1–5×). The owner says that more
  of his work is delegated and long-running. The subagent's ceiling could use the measured run
  time where it exists. This also has the coverage problem. It changes `budget.PATIENCE`
  semantics, so it is the owner's decision.
- **C. A warning only.** The card shows an amber note when the subagent pick has a row and a
  cheaper enabled variant has a higher index within patience. Nothing is replaced. This is the
  smallest step that makes the data affect a decision.

My recommendation: phase 1 now. Look at **C** after one more index version, when coverage of the
Copilot-sold efforts is known.

Note: the index includes Terminal-Bench 4.1, and `agentic_score` also uses it (changelog 2.16).
The two are not independent evidence, but the harnesses differ.

## 4. Data model

**Collector** `kvasir/collectors/aa_agents.py`, `SOURCE = "aa-agents"`, `URL` from
`KVASIR_AA_AGENTS_URL`. It has its own source and run log, so a broken agents page never stops
the main board.

- `parse(raw) -> (rows, meta)` is pure, and its fixture is the saved HTML. It decodes
  `"benchmarkRows":[` with `raw_decode`, as `parse_board` does. It reads the version from the
  raw HTML.
- **Guards** (each one raises `ValueError`, and the last good reading stays):
  - `MIN_ROWS = 50` rows decoded (68 today).
  - `MIN_NAMED = 40` rows with model + effort + cost + wall time (61 today).
  - The index version must parse. **[owner]** The recommendation is to refuse without it. The
    scale changes each month, and a reading without its version cannot be compared to anything.
  - Each row has exactly the 3 component names that the first row has.
- Row → observation: `model_key`, `effort`, `score` (×100, 1 dp), `cost_uusd` (`usd_to_uusd`;
  `None` if missing or `isUnavailable`, never 0), and in `data_json`: `harness` (slug),
  `harness_label`, `copilot_harness` (bool from `agentCreator.slug`), `source_id`,
  `components` {frontiercode, terminal_bench, swe_atlas_qna}, `wall_seconds`, `steps`,
  `tokens_in/out/cached/total`, `cache_hit_rate`, `refusal_rate`, `fallback_rate`,
  `reward_hacking` {per benchmark, `null` when not reviewed}. The rows without identity are
  archived with `effort = "default"` and `identified: false`, and the API filters them out.
- `meta`: `benchmark_version`, `components` (name + `refDatasetName`), `row_count`,
  `named_count`, `as_of` (max `materializedAt`).
- Poll every 12 h (`KVASIR_INTERVAL_AA_AGENTS`, 720). The page changes about once a day at most.

**DB.** No schema change. Snapshots and observations use `source = "aa-agents"`. Content-hash
dedup and the in-place `meta_json` refresh already work. There is more than one row per
(model, effort), so `/api/history` for this source must group by `harness` too. No
`drift_history` series is necessary, because this is not drift.

**Versions.** `db.benchmark_versions(db, "aa-agents")` already gives the timeline. The page note
is the same six-week rule as today. The archive starts at v2.1. The earlier versions (v1.5
Sept–Oct, v2.0 Oct–Nov 2026) are known only from the methodology page. Link to that page, and do
not back-fill.

**API.** `/api/view` gets one block. Also, the subagent slot in each plan gets `agent_run`.

```json
"coding_agents": {
  "benchmark_version": "2.1", "version_since": "2026-12-01T…", "as_of": "2026-12-01T03:29:54Z",
  "components": ["FrontierCode-AA 2.0", "Terminal-Bench 4.1", "SWE-Atlas-QnA-AA"],
  "rows": [{"key": "gpt-6.2-sol", "effort": "high", "label": "GPT-6.2 Sol · High",
            "harness": "codex", "harness_label": "Codex", "copilot_harness": false,
            "available": true, "unavailable_reason": null, "shown_by_default": true,
            "score": 47.5, "components": {"frontiercode": 38.3, "terminal_bench": 53.5, "swe_atlas_qna": 50.5},
            "cost_uusd": 763844, "per_run_credits": 76, "wall_minutes": 10.6,
            "steps": 42, "cache_hit_rate": 0.94, "fallback_rate": 0.0}],
  "unidentified": ["Devin CLI - GPT-6 Luna (Max)", "…"],
  "harness_spread": {"label": "GPT-6 Luna · Max", "min": 17.2, "max": 25.9, "harnesses": 14,
                     "copilot_rank": 10, "copilot_score": 21.1}
}
"plans.<tier>.<patience>.roles.subagent.agent_run":
  {"harness_label": "Codex", "effort": "high", "exact": true, "score": 47.5,
   "per_run_credits": 76, "wall_minutes": 10.6, "loop_factor": 1.9, "benchmark_version": "2.1"}
```

`cost_uusd` is converted with `_usd()` and the quoted credit rate at the edge, as for the rest of
the page. `loop_factor` is `wall_minutes / task_minutes` of the same (model, effort), and is only
present when both are measured.

**Changelog.** This adds one entry ("Coding agents", `where: {panel: "agents"}`), which is a
version bump. Add `"agents"` to the panel ids that the changelog test checks. The Method panel
gets one paragraph: what a row is, why minutes are a different clock, and the Default Fallback
note.

## 5. Effort and open questions

**Estimate: about 1.5 days of agent work.** Collector, fixture and tests: 0.5 d (pure parser,
guards; one test each for the half-read refusal, the null-effort exclusion and the version
refusal). API block, subagent `agent_run` and history grouping: 0.5 d. Tab, card line, method
text and changelog: 0.5 d. The mockup already fixes the markup.

**Open questions [owner]:**

1. A tab and a card line, or only the "Agent index" column (the smaller alternative)?
2. If the version string does not parse, refuse the reading (recommended) or archive it as
   "version unknown"?
3. Phase 2: keep display only, or do C (a warning), A (all-or-nothing seat) or B (the run clock
   for the delegated seat)?
4. Claude Code rows run with Claude Code's default fallback: 4.5–9% of attempts were finished by
   another model after a refusal. Show the rows with the fallback column (recommended), or hide
   them?
5. Do you also want the 28 harness-comparison rows (GPT-6 Luna and GLM-5.3-Flash in 14 harnesses)
   in the default view? Today the default view shows only the best harness and Copilot CLI.
6. Should the top strip get a fourth freshness chip now, or only when the source affects a pick
   (recommended)?
