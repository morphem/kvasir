# exp-03 — Explorer Brief: BlinkNeuron Triad Cohesion, Collector Resilience & Archive UX

- **Date:** 2026-12-14
- **Author:** Controller
- **Audience:** Explorer (Astra)
- **Baseline:** `main` @ `324e2eb` (`v2.24`, live at `https://kvasir.blinkneuron.eu/`, `214` passing tests, 13 native ES modules under `web/js/`)

## Context

`v2.23` (EXP-01 Batches A–C) and `v2.24` (EXP-02 Stage 1: native ES modules, card-to-map jump, 2-variant comparison) are both live in production. Controller is now running the **EXP-02 Stage 2 (`v2.25`) evidence gate** for the Personal 3×$20 subscriptions lens.

To keep momentum across the BlinkNeuron ecosystem (`Kvasir` ↔ `Bifrost` ↔ `Edda`), `EXP-03` focuses on three structural areas that do **not** collide with the Personal-lens implementation:

---

## Part 1 · BlinkNeuron Triad Cohesion (`Kvasir` ↔ `Edda` ↔ `Bifrost`)

Inspect local sibling repos read-only (`../edda/`, `../bifrost/`) alongside Kvasir (`kvasir/edda.py`, `kvasir/edda_map.json`, `kvasir/agents.py`, `web/js/links.js`, `tests/test_edda_bridge.py`, `tests/test_siblings.py`):

1. **Edda lifecycle & deprecation intelligence + eliminating manual `edda_map.json` churn:**
   - Check what fields Edda's public `kvasir-map.json` (and model cards) actually publish today — specifically official **deprecation / retirement / shutdown dates**, vendor IDs, and release metadata.
   - Design the cleanest, offline-safe way to eliminate manual `kvasir/edda_map.json` commits (compare: server-side validated periodic sync into SQLite with bundled fallback vs automated release-prep refresh script + schema validation) **and** propose whether/how Kvasir should surface upcoming **Edda shutdown/deprecation dates** on cards, tables, or map details (without breaking Kvasir's public-source and offline-test invariants).
2. **Tightening the `Kvasir` ↔ `Bifrost` contract:**
   - Kvasir now links from `Coding agents` to Bifrost's `/harnesses/#mode=org&cmp=...`, and `v2.25` will add the Personal `#mode=ind` 3-plan link.
   - Audit all harness IDs, provider IDs, and URL fragments across both repos: where can contract drift still happen silently, and is there one more high-value contextual bridge (for example: linking from Kvasir's role cards or comparison panel to the matching Bifrost harness/control-plane view) that stays clean and zero-coupling?

---

## Part 2 · Collector Observability, Transient Retry & Dead-Code Retirement

Inspect `kvasir/collect.py`, `kvasir/scheduler.py`, `kvasir/db.py`, `kvasir/config.py`, `kvasir/collectors/artificialanalysis.py`, `kvasir/collectors/aa_agents.py`, and `kvasir/collectors/stupidlevel.py`:

1. **Structured failure diagnostics & one-shot transient retry:**
   - `artificialanalysis` (`133/662` lifetime failed runs) and `aa-agents` (`5/25`) still record only lifetime totals and raw `last_error` strings, and a transient network/5xx hiccup waits a full 3h/12h interval (`scheduler.py:43-54`).
   - Design the smallest schema-safe or local-log upgrade to record failure stage, HTTP status class, sanitized public error category, 7-day / 30-day failure counts, and consecutive failures — plus **one delayed retry** for transient transport/5xx errors under the existing collection lock (never retrying parser `ValueError` failures in a tight loop!).
2. **Clean retirement of dead AI Stupid Level polling code:**
   - Map out the exact safe removal of dead network wrappers, credential loading, and scheduler branches for `stupidlevel` and `stupidlevel-history` while preserving: the retired registry, archived read endpoints (`/api/history?source=stupidlevel`, `/api/drift/{model_key}`), parser fixture tests, `drift_live = False` guarantees, and backward-compatible API fields (`drift_history.interval_minutes` if any client/test expects it).

---

## Part 3 · Longitudinal Archive UX Check (`/api/history`)

Now that `v2.23` records `effort` on every `/api/history` point and creates a new snapshot when `benchmark_version` changes:
- Give a blunt recommendation (with a concrete minimal design if "yes", or a clear "keep deferred" if "no"): does an on-demand per-variant **score/cost trajectory** inside `#chart-detail` (inline SVG or compact milestone list, strictly breaking across benchmark version re-baselines) earn its code weight under *"Simplify before adding"*, or is Budget's "Recent verdict change" enough?

---

## Deliverables & Coordination

- **Read first:** `docs/collab/BOARD.md`, `docs/collab/LOG.md`, `CLAUDE.md`, `kvasir/edda.py`, `kvasir/agents.py`, `kvasir/collect.py`, `kvasir/scheduler.py`, `kvasir/db.py`, `kvasir/config.py`, `web/js/links.js`, `web/js/sources.js`, and read-only `../edda/` + `../bifrost/` exports.
- **Branch coordination:** Controller is running `EXP-02 Stage 2` (`v2.25` Personal lens) on `main`. Deliver `EXP-03` as a crisp, evidence-backed design spec in `docs/collab/exp-03-<slug>.md` (documentation-only on an `exp/exp-03-<slug>` branch from `324e2eb` so there are zero code merge conflicts with `v2.25`).
- **Guardrails:** Follow `docs/collab/BOARD.md` (English under ASD-STE100, never include employer/organisation names, never relax collector guards, never scrape AI Stupid Level).
- **Handoff:**
  1. Update `docs/collab/BOARD.md` (`BRIEF` -> `EXPLORING` -> `REVIEW`).
  2. Write `docs/collab/exp-03-<slug>.md`.
  3. Append `PROPOSAL EXP-03` to `docs/collab/LOG.md`.
  4. Report back to the owner in Polish.
