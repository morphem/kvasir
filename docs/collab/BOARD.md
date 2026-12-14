# Collaboration Board — Kvasir

## Current Goal
1. **Controller (in progress on `main`, shipping as unified `v2.25`):**
   - **Step 1 (`EXP-03` §2, §3, §4, §5):** Safe failure categories + 7d/30d counts + one-shot 5-min transient retry (`artificialanalysis`, `aa-agents`), dead AI Stupid Level polling cleanup, `URLSearchParams` Bifrost fragment validation + 2-variant harness compare link, and on-demand "Score and cost history" disclosure in `#chart-detail`.
   - **Step 2 (`EXP-02` Stage 2):** Personal 3×$20 subscriptions lens (`ChatGPT Plus · Codex CLI`, `Claude Pro · Claude Code`, `Paid Google AI Pro · Antigravity CLI`) under strict effort policy (3 live `.md` readers + reviewed Codex effort extract, Option C, 48h grace period, session-only plan pause, Bifrost `#mode=ind` link), plus unified `v2.25` changelog & `tools/x1-run` verification.

## Guardrails (Controller)
- **Two sacred invariants (`CLAUDE.md`):** Never show a benchmark score without the effort it was measured at, and never treat a half-read source as valid data (`MIN_ROWS`, `MIN_NAMED`, `MIN_PRICED`, version guards). Never "fix" a parser by relaxing guards.
- **No organisation names or private data:** Kvasir is public at `kvasir.blinkneuron.eu`. Never put employer, client, account, or internal project names in code, docs, commits, or UI copy. Every number must trace to a public source.
- **Money & availability invariants:** Keep money in integer micro-dollars (`*_uusd`), derive availability from public data + `KVASIR_DISABLED_MODELS` family matching (never a hand-kept allowlist that silently drifts), and keep the AI-credit rate parsed from GitHub's docs.
- **Zero-framework, Baseline web platform:** Keep Python + FastAPI + SQLite and vanilla HTML/CSS/JS + inline SVG. No frontend framework, no chart library, no ORM, no polyfills. Keep semantic BlinkNeuron tokens (`cyan` = fits, `violet` = gap, `sky` = subagent/delegation, `amber` = caveat) and dark/light `bn.theme`.
- **Protect live state & branches:** Never edit `main` directly during exploration, never write to live `/data/kvasir.db`, and never deploy to Node304 without Controller review and owner approval. Put any code prototype on a dedicated `exp/exp-XX-<slug>` branch.
- **Verification gate before any future merge:** `.venv/bin/pytest -q` (offline fixture tests) and `tools/x1-run` (Playwright smoke + dark/light screen check on X1-255). Every user-visible deploy adds a `kvasir/changelog.py` entry.
- **Language:** Write all `docs/collab/` files, code, docs, and UI copy in English under ASD-STE100 discipline (`CLAUDE.md` approved UI exception). Speak to the owner in Polish.

## Active Items

| ID | Topic | Owner | Status | Artifact |
|---|---|---|---|---|
| EXP-01 | Fresh-eyes product, scoring, UX, collector, and ecosystem audit of Kvasir (`v2.22`) + collector prototype (`1a19cc2`) | Explorer | APPROVED | [Verdict audit and prototype](exp-01-verdict.md) |
| EXP-02 | Personal 3×$20 subscriptions lens (OpenAI + Anthropic + Google) alongside default org Copilot + vanilla ES-module & interactive UX refresh | Explorer | APPROVED | [Personal lens and frontend design](exp-02-personal.md) |
| EXP-03 | BlinkNeuron triad cohesion (Edda lifecycle/sync + Bifrost contract), collector observability/retry + AISL cleanup, and `/api/history` UX check | Explorer | APPROVED | [Model links, collection failures and archive detail](exp-03-bridges.md) |

Status values: `BRIEF` -> `EXPLORING` -> `REVIEW` -> `APPROVED` | `REVISE` | `PARKED`

## Owner Decisions (Locked)
- **2026-09-22:** Board scored on Artificial Analysis Intelligence Index (per-effort score, cost per task, time per task from the same runs); CursorBench archived.
- **2026-10-14:** Under a patience ceiling, untimed variants cannot take a loop seat (held to a timed lower effort floor or excluded until `Any` pace).
- **2026-11-19:** Three roles only (Architect, Worker, Subagent; scout retired as an effort dial on the Worker card). A tier is a daily allowance to use up; spare capacity reports throughput (`extra_per_day`), not a surplus walk to dearer models. Subagent climbs on `agentic_score` (`AutomationBench-AA` + `Terminal-Bench 4.1`) from 75% of the leader at `<= $0.75/pp`.
- **2026-12-01:** AI Stupid Level retired (paid-only API + anti-scraping ToS); archived reading stays visible, drift veto stays off (`DRIFT_LIVE = False`). Do not scrape it.
- **2026-12-01:** AA Coding Agent Index ships as Phase 1 (context only, no pick changes); version parsing is required (refuse reading without version). LiveNerf is a one-line Drift note, never a veto.
- **2026-12-06:** Kvasir is the model-benchmark pillar of the BlinkNeuron triad (`Kvasir` = pick model, `Bifrost` = pick control plane/harness, `Edda` = official model cards & lifecycle).
- **2026-12-11:** `FrontierCode-AA 2.0` ships as coding context only (no pick changes); `Include models we cannot run` toggle uses a fixed label and amber caveat state.
- **2026-12-13:** Dual-agent Mode A (manual Paseo session switch) via committed `docs/collab/` blackboard.
- **2026-12-13:** `GPT-6.3 Astra` (`gpt-6.3-astra`) disabled in default organisation Copilot config alongside `gpt-6-astra`, `gpt-6.2-astra`, and `fable`. `POST /api/refresh` gated behind operator token (`KVASIR_REFRESH_TOKEN` / `/data`). EXP-01 Batches A–C deployed as `v2.23`.
- **2026-12-14:** EXP-02 approved in two phases: **Stage 1 (`v2.24`)** native ES-module split + card-to-map jump + 2-variant comparison; **Stage 2 (`v2.25`)** Personal 3×$20 subscriptions lens (Option C without Copilot credit conversion, native routes only in v1, 48-hour evidence grace period, session-only plan pause, strict effort policy after evidence gate).
- **2026-12-14:** EXP-03 approved (§2 Bifrost fragment validation + 2-variant harness link, §3 collector failure categories + 7d/30d stats + 1× transient retry, §4 dead AI Stupid Level polling removal, §5 on-demand variant history in `#chart-detail`), combined with EXP-02 Stage 2 into `v2.25` in two sequential commits. Edda lifecycle notices wait for Edda to export `vendorId` and typed events.
