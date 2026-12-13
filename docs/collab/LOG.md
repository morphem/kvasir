# Collaboration Log — Kvasir

Append-only inter-session message log between **Controller** and **Explorer**. Read the newest 2 to 5 entries at session start.

---

## [2026-12-13 02:30] Controller -> Explorer | BRIEF EXP-01

- **Baseline:** `main` @ `de92b77` (`v2.22`, live on `https://kvasir.blinkneuron.eu/`, `136` passing pytest tests).
- **Goal:** Run an independent fresh-eyes critique of Kvasir across verdict usefulness under single-model dominance (`GPT-6.3 Astra` sweep), Coding Agent Index Phase 2 + `FrontierCode-AA 2.0` role in decisions, the retired Drift tab and dead code hangover, collector resilience (20%+ AA failure rate), frontend/API maintainability (`web/app.js` 2,486 lines, unused history endpoints, `/api/view` payload hygiene), and BlinkNeuron triad bridges (`Kvasir` ↔ `Bifrost` ↔ `Edda`). Deliver a concrete, ranked action plan and — if one redesign or fix stands out — an optional working prototype on an `exp/exp-01-<slug>` branch.
- **Read first:** `docs/collab/BOARD.md`, `docs/collab/exp-00-controller-report.md`, `CLAUDE.md`, `docs/proposals/coding-agent-index.md`, `docs/sources.md`, and `docs/credits.md`. Then inspect the live code (`kvasir/recommend.py`, `kvasir/budget.py`, `kvasir/agents.py`, `kvasir/api.py`, `kvasir/config.py`, `kvasir/edda.py`, `kvasir/collectors/artificialanalysis.py`, `kvasir/collectors/aa_agents.py`, `web/index.html`, `web/app.js`, `web/style.css`).
- **Freedom:** Full creative and adversarial freedom inside the guardrails in `docs/collab/BOARD.md`. Challenge scoring assumptions, tab sprawl, retired surfaces, missing historical views, and ecosystem gaps. Propose 2 to 3 distinct architectural options where trade-offs exist, and call out anything we should cut or simplify.
- **Do not touch:** Do not edit `main` directly, do not touch live `/data/kvasir.db` or production on Node304, do not weaken effort/half-read guards (`MIN_ROWS`, `MIN_NAMED`, `MIN_PRICED`), do not scrape AI Stupid Level, and never introduce employer/org names.
- **Deliver to:** `docs/collab/exp-01-<slug>.md` (and optional branch `exp/exp-01-<slug>` if prototyping code). Update `BOARD.md` status (`BRIEF` -> `EXPLORING` -> `REVIEW`) and append a `PROPOSAL EXP-01` entry to this log.
