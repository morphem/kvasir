# Kvasir

[Compare models](https://kvasir.blinkneuron.eu/) · [Read the method](https://kvasir.blinkneuron.eu/method/)

**Which agent do I start for this task, today?**

Built for internal use inside one organisation, where the model list is whatever its GitHub Copilot
subscription enables and the budget is an AI-credit tier. Hosted on a personal domain so it is one
link away; it carries no company data — every number comes from public sources.

One page that merges two live sources into one answer, and keeps the history behind it:

| Source | What it contributes |
|---|---|
| [Artificial Analysis](https://artificialanalysis.ai/models) | Intelligence Index, cost per task and time per task — **always per effort level**, all from the same runs |
| [GitHub Copilot docs](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing) | What our Copilot enables, and what a million tokens costs |
| [Artificial Analysis Coding Agent Index](https://artificialanalysis.ai/agents/coding-agents) — *context* | A model inside a real coding agent (Codex, Claude Code, Copilot CLI, ...): score, cost and wall time of one whole run, per harness and effort. The Coding agents tab and one line per role card; it changes no pick |
| [LiveNerf](https://github.com/ninjahawk/livenerf) — *context* | Whether Opus 5.5 through Claude Code changed since launch week, in 10-day windows. One note under Method, "Archived drift"; it vetoes nothing |
| [AI Stupid Level](https://aistupidlevel.info/) — *archived* | Drift: whether a model is quietly getting worse under the same name. Retired on 2026-11-26, when its data API became paid-only; the page shows its last reading with its date, and drift no longer changes a pick |

Three roles come out of it — **architect** (plans and decomposes), **worker** (does the typical
job, and at a lower effort the mechanical one) and **subagent** (what the architect delegates to,
chosen on agentic evaluations) — each filled by whichever model wins on today's data, not by a
hard-coded list. The architect's card also says the *distance* to the worker, because the useful
question is rarely "which is best" but "is the upgrade worth it here".

On top of that sits the **AI-credit layer**: pick your Copilot credit tier (Basic / Heavy / Power)
and the whole page re-answers for it — which model each role can afford, and what the rest of each
working day's credits buys: so many more worker tasks, subagent runs or plans. The rate it converts with
(1 AI credit = $0.01) is read out of GitHub's own pricing page rather than hardcoded. See
[`docs/credits.md`](docs/credits.md) for the verified quotes, the workload model, and what each
tier turns out to afford.

The second switch is **patience**: how long one task may take on the worker and the subagent
(Fast, Balanced, Any). Those are the loops — prompt, read, correct, prompt again — so one
slow loop makes the whole session slow; the same model can finish a task in a minute at one effort
and seven at another. The architect plans once and is never on that clock.

The first tab is the **map**: intelligence against cost per task, time per task and output tokens
per task, drawn the way Artificial Analysis draws them — a split in each axis, the top-left quadrant
marked as the place to shop, the Pareto line through what nothing beats. Links can name a chart
(`?map=time`) and draw the rest of the market behind our board for scale (`&market=1`).

Every reading is archived in SQLite, deduplicated by content hash, so the page behaves like a
weather report while the database keeps the climate record.

## Run it

```bash
uv venv && uv pip install -e ".[dev]"
.venv/bin/uvicorn kvasir.api:app --port 8688     # http://127.0.0.1:8688
.venv/bin/pytest -q
```

Docker:

```bash
docker run -d --name kvasir -p 8688:8688 -v /mnt/user/appdata/kvasir:/data \
  ghcr.io/morphem/kvasir:latest
```

On Unraid, copy `unraid/my-Kvasir.xml` into `/boot/config/plugins/dockerMan/templates-user/` and
add the container from the template — updates then arrive the normal Unraid way. See
[`docs/deploy.md`](docs/deploy.md).

## Check unpushed work on X1-255

Run `tools/x1-run` from the lab to test the current working tree on X1-255. Use
`tools/x1-run test` or `tools/x1-run screens-light` to select one suite.

The screen check uses saved fixtures and captures each tab in light and dark at 1920×1080
and 390×844. The runner prints the local results directory. Open `summary.tsv` for timings
and `screens/` for the PNG files.

GitHub Actions (`ci.yml`, `docker-publish.yml`) also run on the self-hosted X1-255 runner.
When X1-255 is off, dispatch the workflow with `runner: github`, or set the repository
variable `KVASIR_CI_RUNNER=github`.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `KVASIR_DATA_DIR` | `/data` | Where the SQLite archive lives |
| `KVASIR_INTERVAL_AA` | `180` | Artificial Analysis poll interval, minutes |
| `KVASIR_AA_BOARD_URL` | `…/leaderboards/models` | The Artificial Analysis leaderboard: every variant in one table. Each variant's own page (`/models/<slug>`) is read once for its identity and time per task |
| `KVASIR_INTERVAL_COPILOT` | `720` | Copilot pricing poll interval, minutes |
| `KVASIR_AA_AGENTS_URL` | `…/agents/coding-agents` | The Artificial Analysis Coding Agent Index page |
| `KVASIR_INTERVAL_AA_AGENTS` | `720` | Coding Agent Index poll interval, minutes |
| `KVASIR_INTERVAL_LIVENERF` | `1440` | LiveNerf README poll interval, minutes |
| `KVASIR_DISABLED_MODELS` | `grok-4.5,grok-4.6,fable,kimi-k2.7,gpt-6-astra,gpt-6.2-astra` | Model *families* Copilot sells but we cannot use. Models absent from Copilot are excluded automatically |
| `KVASIR_AUTOSTART` | `1` | `0` serves the archive and never touches the network |
| `KVASIR_TIERS` | `Basic:13000,Heavy:100000,Power:200000` | AI-credit tiers to report on, `Name:credits` |
| `KVASIR_DEFAULT_TIER` | `heavy` | Tier shown to a visitor who has never picked one |
| `KVASIR_DEFAULT_PATIENCE` | `balanced` | Patience shown to a visitor who has never picked one: `fast`, `balanced` or `any` |

## API

| Endpoint | Returns |
|---|---|
| `GET /api/view` | Everything the page renders, in one consistent reading (`?all=1` unhides models) |
| `GET /api/health` | Per-source freshness and failure counts |
| `GET /api/history?source=&model=&effort=&days=&harness=` | Archived readings for one model (retired sources `cursorbench`, `speed` and `stupidlevel` stay readable; `harness` narrows `aa-agents` to one series) |
| `GET /api/drift/{model_key}?days=` | Archived drift series (`aisl-run` by default), in the window that ends at its last point |
| `GET /api/recommendations?days=` | The verdict log: every distinct default-board decision in the window, oldest first. Records from v2.23 on also carry `benchmark_version` and `assumptions`; older ones do not. Budget's "Recent verdict change" reads it |
| `GET /api/changelog` | Every release, newest first — what the "What's new" window shows |
| `POST /api/refresh` | Force a collection round now — operator only: `Authorization: Bearer <token>` or `X-Refresh-Token`, token from `KVASIR_REFRESH_TOKEN` or `refresh_token.key` under `/data`; 403 without it, off when none is set |

Krzysztof Prawdzik · BlinkNeuron
