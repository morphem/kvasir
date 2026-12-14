# The sources

What each one is, how it is read, and what it must never be used for. Two sources decide the
picks: Artificial Analysis and GitHub Copilot. Two more are live context and decide nothing: the
Artificial Analysis Coding Agent Index (the Coding agents tab and one line per role card) and
LiveNerf (one note under Method, "Archived drift"). AI Stupid Level is retired since 2026-11-26; the page shows
its last reading as an archive.

## Artificial Analysis — `https://artificialanalysis.ai/models`

Independent evaluation on their own hardware. For every model **at every effort setting** it
publishes the **Intelligence Index** (v5.0.2 since 24 November 2026: nine evaluations —
AA-Briefcase, AutomationBench-AA, GDP-PDF, FrontierCode-AA 2.0, Terminal-Bench 4.1, AA-Omniscience,
HLE-Diamond, CritPt v2 and Terminal-Bench-Science; v4.3 in September 2026 had ten), the **cost of one index task**, the output tokens it took, how
fast the model types, **how long one task takes** and how long you wait before the first answer
token. Quality, price and
time from the same runs — which is why this is the source the board is scored by, since
2026-09-22.

Read from: the page's **React Server Components payload** — the `self.__next_f.push([1, "…"])`
scripts Next.js streams every page with. The collector reassembles the stream, decodes the JSON
it needs with the standard library and ignores everything else. Until 2026-10-07 every model page
carried every variant (665 on 2026-09-22). Since then the data is in two places:

- **The leaderboard** (`KVASIR_AA_BOARD_URL`, `/leaderboards/models`) has one flat table with
  every variant (697 on 2026-10-08): score, cost per task, speed, the wait to the first answer.
  It is read on every run.
- **A variant's own page** (`/models/<slug>`) has the full record: `release.name` and
  `effort.slug` (who it is), the release date, the tokens and the time per task. The leaderboard
  has none of these.

A run reads the leaderboard, then a variant page only when the archive cannot answer: a slug it
has never seen, or a priced variant whose score or cost moved (new runs, so a new time). The rest
keep the identity and the clock they were archived with, by slug. Variants that lose the
(model, effort) fold are kept in the snapshot's `folded` metadata, so they are not read again.
A fresh database reads every page once (~700); after that a run reads a handful. The leaderboard
and page numbers were checked to be equal when this split was made.

**Since 2026-11-14** the leaderboard entries carry no slug: only the record `id` and the
release (`release.slug`, `release.name`). The table also shrank to the ~280 current variants, and
gained the time per task. A variant URL now redirects to its release's page, which holds the full
record of every variant of that release. So an entry is identified by `id`: from the archive
(rows keep `source_id`) when known, otherwise from its release page, read once for all its
variants. A fresh archive reads ~200 release pages once; after that a run reads a handful.

A model Copilot sells that the table dropped (Gemini 3.8 Flash, GPT-6.1 Sol, GPT-6 Astra on
2026-11-18) is still scored on its own page, so the run reads that page too (`off_board`, by the
shortest archived slug). A 404 there means the site retired it: the model then joins the ones
nobody scores, as any unbenchmarked model does. **Only a 404 retires a model.** An HTTP 200 page
with no record of that model (empty HTML, another release, a changed shape) fails the run, and
the last good reading stays.

**The leaderboard's version is the board's version.** The index version is read from the
leaderboard page. A variant, release or off-board page can name an older index (its model may
not have been re-run), so page versions are used only when the leaderboard names none, and the
archived version only when no page names one either. The `MIN_ROWS` / `MIN_PRICED` guards are
checked again after the (model, effort) fold, because folding can merge entries the first count
saw as separate.

Three things that are *not* the data, and why the collector does not use them:

- The **schema.org `Dataset` blocks** (JSON-LD) carry only the top twenty of each chart. The old
  speed reader used them, which is why Sonnet 5, Terra and Sol "had no speed" in September.
- The `/data/*.txt` file the site's own charts load is **encrypted**. It is left alone.
- Their free REST API (`/api/v2/data/llms/models`, key required) has the score, token prices and
  speed, but **no cost per task, no time per task and no effort**: the board cannot be built from it.

This payload is an implementation detail of their site, not an API. The parser therefore refuses
a half-read page: fewer than `MIN_ROWS` variants or `MIN_PRICED` priced ones raises, and so does a
variant page that does not answer. The run log records it, and the page keeps the last good reading.

What each field means, and how it is used:

| Field | Their words | Used as |
|---|---|---|
| `intelligenceIndex` | "Artificial Analysis Intelligence Index" | the score; decides the roles |
| `intelligenceIndexCostPerTask.cost.total` | "Weighted average cost (USD) per Intelligence Index task" | the price of a task; the credit budget and the cost map |
| `intelligenceIndexOutputTokensPerTask.output` | "Weighted average number of output tokens used to run one task" | the tokens map; shown, never decides |
| `intelligenceIndexTimePerTask` | "Weighted average decode time per task; excludes TTFT and overhead time" (seconds in the record, minutes on their chart) | the length of one loop; patience filters the loop roles by it, and the time map plots it |
| `timeToFirstAnswerToken.total` | "Seconds to first answer token received · Accounts for reasoning model 'thinking' time" | when a loop starts; shown, never decides |
| `timescaleData.medianOutputSpeed` | "Output tokens per second" | how fast it types; shown, never decides |
| `endToEndResponseTime.total` | "Seconds to output 500 tokens, including reasoning model 'thinking' time" | one exchange; shown |
| `terminalBench41` (`scores["terminalbench-4-1"]` in the table) | Terminal-Bench 4.1 (4.0 until index v5.0.2) | half of the subagent's agentic score; never mixed with 4.0 |
| `scores["automationbench-aa"]` (table only) | AutomationBench-AA | the other half of the subagent's agentic score |
| `scores["frontiercode-2-0"]` (`frontierCode20` on a page) | FrontierCode-AA 2.0, a share in 0–1 | `frontiercode` in points; model-level coding context, shown, never decides. A value outside 0–1 is dropped. Not the same number as the FrontierCode component of the Coding Agent Index, which runs inside a harness |

**The unit is an Intelligence Index task**, a weighted average over nine evaluations (ten before v5.0) — some of
them agentic and long, some a single hard question. It is not a CursorBench task, and credits per
task before and after 2026-09-22 are not the same measurement (see `docs/credits.md`).

**A new release is timed before it is priced.** GPT-6 Luna and GPT-6 Sol appeared on release day
with a score, a speed and token counts but no cost per task. Such a variant is on the board and
never in a role: a budget cannot be planned on no price, and estimating one from token counts
needs a cache-hit assumption that moves the answer by a factor of three. It joins the roles when
the price is published.

**Waiting is per effort; typing speed is not.** Reasoning effort *is* the waiting: Opus 5.5 answers
in 13 seconds at high and 170 at extra high. A variant without its own wait has no wait. Decode
rate belongs to the model and its hardware, so a variant that was not timed shows its family's,
labelled with the effort it came from. **Do not** write a rule that treats a missing measurement
as a slow model.

**Non-reasoning modes have no effort** and never reach the board — no number is shown without the
effort it was measured at. They are archived like everything else.

Polled every 3 hours, so a release that gets its price lands on the board within three hours of
it — GPT-6 Luna and Sol were timed but unpriced on their release day, 2026-09-22. The
Intelligence Index is versioned, and a new version is a re-baseline:
`db.benchmark_versions()` keeps the timeline and the page says so for six weeks after a change.

## Artificial Analysis Coding Agent Index — `https://artificialanalysis.ai/agents/coding-agents`

A model inside a real coding agent (Codex, Claude Code, Antigravity CLI, Copilot CLI and others),
working a whole task alone on three agentic evaluations with equal weight: FrontierCode-AA 2.0,
Terminal-Bench 4.1 and SWE-Atlas-QnA-AA (index v2.1 on 2026-12-01). One row is **harness + model +
effort**: index score, component scores, cost and wall time per run, steps, tokens, cache hit rate,
and safety counts. Methodology: <https://artificialanalysis.ai/methodology/coding-agents-benchmarking>.
Collector `kvasir/collectors/aa_agents.py`, source `aa-agents`, URL `KVASIR_AA_AGENTS_URL`, polled
every 12 h (`KVASIR_INTERVAL_AA_AGENTS`).

Read from: the RSC stream of the page, the value of `"benchmarkRows":[…]` (68 rows on 2026-12-01).
Eight of those rows are not inline: they are RSC references such as
`"$67:props:children:props:rows:0"` to the headline cards' element, and the parser follows them.
The index version ("Coding Agent Index v2.1") is only in the server-rendered HTML.

**Since 2026-12-08 the table is split.** `benchmarkRows` is the primary table; `comparisons[]`
holds one group per model tested across harnesses, each with its own `rows` (inline or RSC
references). The parser reads both and merges them **by row `id`, with `benchmarkRows` taking
precedence** when an ID appears in both. A comparison row that repeats a primary row with other
numbers never replaces it. 77 rows, 67 named on 2026-12-13.

**`"$undefined"` is absent.** Next.js writes an undefined value as the string `"$undefined"`. On
2026-12-13 three reasoning rows carried `"effort": "$undefined"` (Beam 1.0, Qwen3.8 Max, Step 5
Preview). The parser treats that string, and any non-object where an object is expected, as
absent: the row has no effort, so it is archived unidentified. Flags count only as JSON `true`.

- **Identity is by rule**: `model_key(model.release.shortName)` plus `model.effort.slug`. A row with
  `model: null`, a router (`isRouter`, two models) or a reasoning row with no effort is archived with
  `identified: false` and is never shown with numbers; the tab lists it by name (6 rows on
  2026-12-01). Never derive identity from `displayLabel`.
- **The harness is keyed on `agentSlug`, or `harnessSlug` when `agentSlug` is empty, null or
  `"$undefined"`** (comparison rows often carry only `harnessSlug`); the display names have two
  spellings for one harness.
  `agentCreator.slug == "github"` marks Copilot's own harness (Copilot CLI): only those rows are a
  setup Copilot users can run as it is.
- **Money**: `mean.costUsd` → `cost_uusd` (micro-dollars); `None` when missing or `isUnavailable`.
- **Guards** (each raises, and the last good reading stays): a row (or a comparison reference) that
  does not resolve to an object with an `id`; an identified run with no harness; fewer than
  `MIN_ROWS` (50) distinct rows; fewer than `MIN_NAMED` (40) identified rows with a score, a cost
  and a wall time; a row whose three components differ from the first row's — compared on the
  source's dataset names *with* their version suffix, so `frontiercode-v3.0` beside
  `frontiercode-v2.0` is refused; or **no index version** (owner, 2026-12-01: a reading without its
  version cannot be compared with anything, so it is refused, not archived as "unknown").
- `db.benchmark_versions(db, "aa-agents")` keeps the version timeline; the tab says so for six weeks
  after a change. The archive starts at v2.1; earlier versions are on the methodology page only.

How the page uses it (phase 1, owner 2026-12-01): **no pick changes.** The tab shows, by default, for
each (model, effort) we can start its best harness, plus every Copilot CLI row of a model we can
start; the full-board switch opens every identified row. Each role card names its pick's run, or
says it was not run at that effort and names the nearest measured effort of the same model with
its harness. Nothing is estimated. Wall minutes are a whole run, a longer clock than the patience
ceiling's loop, and are never compared with it. The phase 2 options are in
`docs/proposals/coding-agent-index.md`.

## LiveNerf — `https://github.com/ninjahawk/livenerf`

An independent, pre-registered drift series (MIT): a frozen panel of knowledge and reasoning
questions (GPQA Diamond, MMLU-Pro, competition math, AIME) run once a day on **Opus 5.5 through
headless Claude Code on a Claude Max subscription**, compared in 10-day windows with launch week.
Collector `kvasir/collectors/livenerf.py`, source `livenerf`, reads the results table of
`https://raw.githubusercontent.com/ninjahawk/livenerf/main/README.md` (columns #, window,
samples, score, Δ vs baseline ± SE, output tok, control Δ, CLI, decision). Polled daily
(`KVASIR_INTERVAL_LIVENERF`).

Guard: no table with a `decision` column, or fewer than 2 parsed windows, raises. The table
publishes no effort, so rows are stored at `default` and the page says so.

How the page uses it: one attributed line under Method, "Archived drift" — the number of windows with no change,
and the latest window's Δ ± SE in points with its dates. It is **not** a veto and not a score: it
measures one model, not coding, and not through Copilot, and the line says all three.

## Retired: AI Stupid Level — `https://aistupidlevel.info/`

**Not polled since 2026-12-01.** On 2026-11-26 `GET /api/v1/models` started to answer 402
`plan_required`: the free key tier is retired, and the Data API needs a paid plan. The site's
terms forbid collecting its data "with bots or scrapers… instead of using the Data API with a
key", and showing it on a public page needs its permission, so Kvasir stopped reading it
(owner's decision, 2026-12-01). The dashboard's own `/api/dashboard/history/{id}` still served
per-run scores without a key until then — that is why the run-history series reaches
2026-12-01 — but reading it is the collection the terms forbid. Do not turn it back on. The last
dashboard reading is 2026-11-26T17:11:28Z.

What stays: the snapshots and both drift series are in the archive and readable through
`/api/history?source=stupidlevel` and `/api/drift/{model_key}`. Method's "Archived drift" section shows the last
reading with its date, and its seven-day window ends at the last run-history point, not today.
The source chip says *archived*, not *failing*. The drift veto is off (`recommend.DRIFT_LIVE`),
so no drift score moves a pick. The collector module keeps only its parser (for the archive and
its fixture test): the network readers, the run-history backfill and the
`KVASIR_STUPIDLEVEL_API_KEY` setting were removed in v2.25. A replacement is a separate decision.

What follows describes the source as it was read until then.

Continuously re-benchmarks models and publishes a 0-100 score with a trend, a confidence interval
and a staleness flag. This is the drift signal: the answer to "Sonnet felt fine last week and feels
stupid today — is that me?".

Read from the site's JSON API. **In September 2026 it split in two**, which is worth knowing
before debugging a half-frozen drift section:

- `GET /api/v1/models` — current score per model. **Key-only** since 2026-09-04
  (`Authorization: Bearer asl_live_…`, free tier 10 calls a day, 1 a minute). The legacy
  `/api/dashboard/scores` now answers 401. Set `KVASIR_STUPIDLEVEL_API_KEY` and the collector uses
  v1; leave it empty and the scores freeze at the last good reading, with the page saying so.
- `GET /api/dashboard/history/{modelId}?period=7d` — that model's individual runs. Still open, no
  key, and still current; this is what draws the sparklines, Δ7d and min–max.

Scores are polled every 4 hours (the free quota is 10 a day); the run history every 6 hours. Both
cadences are environment variables.

**Do not** plot the dashboard score and the run history as one line. The dashboard number is a
smoothed conversion of the runs; they are stored as separate series for that reason. **Do not**
present these scores as effort-specific — the source does not publish the effort it used.

## GitHub Copilot — `https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing`

The billing reference for Copilot's AI credits: every model available, its release status, its
category (Lightweight / Versatile / Powerful) and its price per million tokens, split into input,
cached input, cache write and output. This is the availability filter — a model that wins every
benchmark is irrelevant if it is not on the company's list — and the budget number.

Read from: the page's real `<table>` markup, by column *name* (vendors' tables differ: some carry
Tier/Threshold, some carry Cache write). Long-context tiers are kept as separate rows and the
default tier is the one the verdict prices against. Polled every 12 hours.

**Do not** treat a Copilot price as a per-task cost. It is per million tokens; the per-task figure
comes from Artificial Analysis, and the two only meet in the verdict cards.

## Retired: CursorBench — `https://cursor.com/cursorbench`

Scored the board from 2026-08-18 to 2026-09-22: Cursor's own evaluation of agents on ambiguous,
multi-file tasks, with cost, tokens and steps per task at every effort. Replaced by Artificial
Analysis, which publishes the same per-effort cost and score for far more models and adds the
wait. Its snapshots stay in the archive and readable through `/api/history?source=cursorbench`,
as do those of the JSON-LD speed reader (`source=speed`). Its 3.2 → 4.0 re-baseline on 2026-09-10
is why the benchmark-version timeline exists.
