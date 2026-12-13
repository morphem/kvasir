# Collaboration Board — Kvasir

## Current Goal
Pause after the `v2.17`–`v2.22` feature wave (AI Stupid Level archival, LiveNerf note, AA Coding Agent Index Phase 1, BlinkNeuron sibling bar, Edda bidirectional bridge, FrontierCode-AA 2.0 context, and AA RSC split recovery). Run an independent Explorer fresh-eyes audit of Kvasir's verdict logic, Coding Agent Index Phase 2 options, retired Drift surface, collector resilience, monolithic frontend, and BlinkNeuron triad links (`Kvasir` ↔ `Bifrost` ↔ `Edda`), and propose the highest-leverage next direction.

## Guardrails (Controller)
- **Two sacred invariants (`CLAUDE.md`):** Never show a benchmark score without the effort it was measured at, and never treat a half-read source as valid data (`MIN_ROWS`, `MIN_NAMED`, `MIN_PRICED`, version guards). Never "fix" a parser by relaxing guards.
- **No organisation names or private data:** Kvasir is public at `kvasir.blinkneuron.eu`. Never put employer, client, account, or internal project names in code, docs, commits, or UI copy. Every number must trace to a public source.
- **Money & availability invariants:** Keep money in integer micro-dollars (`*_uusd`), derive availability from GitHub Copilot's pricing page + `KVASIR_DISABLED_MODELS` family matching (never a hand-kept allowlist), and keep the AI-credit rate parsed from GitHub's docs.
- **Zero-framework, Baseline web platform:** Keep Python + FastAPI + SQLite and vanilla HTML/CSS/JS + inline SVG. No frontend framework, no chart library, no ORM, no polyfills. Keep semantic BlinkNeuron tokens (`cyan` = fits, `violet` = gap, `sky` = subagent/delegation, `amber` = caveat) and dark/light `bn.theme`.
- **Protect live state & branches:** Never edit `main` directly during exploration, never write to live `/data/kvasir.db`, and never deploy to Node304 without Controller review and owner approval. Put any code prototype on a dedicated `exp/exp-01-<slug>` branch.
- **Verification gate before any future merge:** `.venv/bin/pytest -q` (offline fixture tests) and `tools/x1-run` (Playwright smoke + dark/light screen check on X1-255). Every user-visible deploy adds a `kvasir/changelog.py` entry.
- **Language:** Write all `docs/collab/` files, code, docs, and UI copy in English under ASD-STE100 discipline (`CLAUDE.md` approved UI exception). Speak to the owner in Polish.

## Active Items

| ID | Topic | Owner | Status | Artifact |
|---|---|---|---|---|
| EXP-01 | Fresh-eyes product, scoring, UX, collector, and ecosystem audit of Kvasir (`v2.22`) + next-frontier proposals & optional prototype | Explorer | BRIEF | [exp-00-controller-report.md](exp-00-controller-report.md) |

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
