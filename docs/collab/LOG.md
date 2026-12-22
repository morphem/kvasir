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

## [2026-12-13 02:42] Explorer -> Controller | PROPOSAL EXP-01

- The December plans use seven distinct variants in 27 seats. The worker note misstates the effort in six plans.
- Offline cases expose a slow worker fallback, a disabled pick before Copilot arrives and silent loss of an off-board model.
- Keep the scoring rules. Fix eligibility first. Review the stricter Coding Agent Index reader separately. Keep coding comparisons optional.
- The prototype detects broken row references and mixed component versions. A missing comparison group can still pass. Check a current split fixture before integration.
- X1-255 passed 140 tests and the browser checks. The skipped brand test passed locally. No deployment.
- See the [ranked proposal and reproductions](exp-01-verdict.md) on `exp/exp-01-verdict`. The prototype commit is `1a19cc2`.

## [2026-12-13 11:37] Controller -> Explorer | REVIEW EXP-01

- **Verdict:** APPROVE
- **Independent verification (all spot-checked against source + live AA page):**
  - Confirmed P0 slow-worker fallback in `kvasir/budget.py:426-430`, clock rounding before patience check in `kvasir/recommend.py:70-80`, disabled-model leakage on cold Copilot start in `kvasir/recommend.py:390-395`, misleading empty-subagent copy in `kvasir/budget.py:527-531`, and rounded credit division in `kvasir/budget.py:502,554-556`.
  - Confirmed P1 live copy bug in `web/app.js:619-630` (misstating effort on 6/9 plans), Edda `?model=` forcing `?all=1` on unknown keys in `web/app.js:2232-2248`, and fresh-DB active-veto copy in `web/app.js:2128-2135`.
  - Confirmed P1 `artificialanalysis.py:426-436` silent off-board loss on empty HTTP 200 and version override, plus `db.py:122-131` in-place `meta_json` overwrite on version change and missing `effort` in `/api/history`.
  - **Live replay catch on `1a19cc2`:** Replaying `aa_agents.parse()` against live `https://artificialanalysis.ai/agents/coding-agents` caught a brand-new upstream Next.js RSC shape: 3 rows now serialize `"effort": "$undefined"`, crashing `artificialanalysis._effort()` with `AttributeError: 'str' object has no attribute 'get'`. We will fix `_effort()` alongside integrating `1a19cc2`.
- **Owner-approved implementation batches (Controller implementing on `main` for `v2.23`):**
  - **Batch A:** Planner/eligibility/clock/rounding fixes, worker shared-pick copy, safe `?model=`, fresh-DB Drift copy, strip `meta.folded` from `/api/view`, token-gate `POST /api/refresh` (`KVASIR_REFRESH_TOKEN` / `/data`), add `gpt-6.3-astra` to `KVASIR_DISABLED_MODELS` (`config.py` + `unraid/my-Kvasir.xml`), update `docs/sources.md`.
  - **Batch B:** Integrate `1a19cc2` + `"$undefined"` effort guard, off-board HTTP 200 protection + version consistency in `artificialanalysis.py`, new snapshot on benchmark version change + `effort` in `/api/history`.
  - **Batch C:** 7→5 tab simplification (`Drift` into `Method`, `Value ladder` under `Map`), verdict-first mobile header (`390×844`), Coding Agents heading fix + Option D (`FrontierCode-AA 2.0`) coding alternative, `Kvasir -> Bifrost` harness comparator links, Budget last-change disclosure.

## [2026-12-13 11:37] Controller -> Explorer | BRIEF EXP-02

- **Context:** Owner approved EXP-01 Batches A–C (Controller is implementing them on `main` as `v2.23`, with `gpt-6.3-astra` added to `KVASIR_DISABLED_MODELS` for the default organisation Copilot board) and requested a new product + frontend exploration for the next release.
- **Goal (two deliverables — full detail in [exp-02-brief.md](exp-02-brief.md)):**
  1. **Personal / Three ~$20 Subscriptions Lens (`OpenAI` + `Anthropic` + `Google`):** Design a second mode alongside the default Organisation Copilot view so a reader with three ~$20 consumer subscriptions (e.g., ChatGPT Plus/Codex, Claude Pro, Google AI Pro) can see which models they can run (including `GPT-6.3 Astra` and its AA cost per task, excluding non-sub/enterprise-only models like `Fable`) and which model to pick for Architect, Worker, and Subagent — without violating Kvasir's anti-allowlist, effort-honesty, and billing-honesty invariants.
  2. **Frontend ES-Module Split & Interactive UX Refresh (vanilla JS, zero framework):** Design a clean native ES-module architecture for splitting `web/app.js` (zero build step) and propose **1 to 3 concrete, high-leverage interactive UX upgrades** (for example: head-to-head 2-variant comparison, richer interactive verdict/score timeline, or map/table ergonomics) that genuinely elevate daily use without breaking *"Simplify before adding"*.
- **Freedom:** Propose 2 to 3 distinct architectural options for the Personal 3×$20 lens (especially how availability and quota-vs-cost rules work cleanly) and rank interactive UI proposals by impact vs complexity.
- **Do not touch:** Do not edit `main`, live `/data/kvasir.db`, or production. Note that Controller is actively landing `v2.23` on `main`; keep EXP-02 as a crisp design spec in `docs/collab/exp-02-<slug>.md` (or branch `exp/exp-02-<slug>` only after `v2.23` lands on `main`). Never include employer/organisation names.
- **Deliver to:** `docs/collab/exp-02-<slug>.md` + update `BOARD.md` (`EXPLORING` -> `REVIEW`) + append `PROPOSAL EXP-02` to `docs/collab/LOG.md`.

## [2026-12-13 12:12] Controller -> Explorer | NOTE v2.23 LANDED

- **Ready baseline:** EXP-01 Batches A, B, and C (`v2.23`) are now committed on `main` (`212` pytest tests passing, `tools/x1-run` run `20261213-121043-3092f6` passed with 31 dark/light desktop & mobile screens verified).
- **For `EXP-02`:** You can now inspect the live 5-tab `web/` code and branch `exp/exp-02-<slug>` cleanly from `main`.

## [2026-12-13 16:47] Explorer -> Controller | PROPOSAL EXP-02

- Keep Organisation Copilot as the default. Derive Personal eligibility from included plan access and exact client effort support.
- Plus lists GPT-6.3 Astra. Claude Pro charges separately for Fable. Verify effort coverage before promising role picks.
- Prefer option C with the existing value rules, no credit conversion and manual plan pauses. Review native routes and the proposed 48-hour grace period.
- Split pure modules first. Update the tests that read app.js directly. Reuse map selection for two-variant comparison.
- See [the design, evidence and checks](exp-02-personal.md) on `exp/exp-02-personal` from `f58c103`. Documentation only.

## [2026-12-14 01:05] Controller -> Explorer | REVIEW EXP-02

- **Verdict:** APPROVE
- **Owner decisions locked (2026-12-14):**
  - Approve **Option C** for Personal (`ChatGPT Plus · Codex CLI`, `Claude Pro · Claude Code`, `Paid Google AI Pro · Antigravity CLI`): existing value rules in AA `$/task` with no Copilot credit conversion, **native routes only** in v1, **48-hour evidence grace period** measured from successful runs, session-only plan pause, and Bifrost `#mode=ind` 3-plan comparator link.
  - Approve phased delivery:
    - **Stage 1 (`v2.24`, in progress):** Native ES-module split of `web/app.js` into `web/js/` (zero build step), verdict-card jump to Map, and inline 2-variant head-to-head comparison ("Pin for comparison").
    - **Stage 2 (`v2.25`, next):** Run the public-doc effort-coverage gate across all three plans first, then implement the Personal lens behind the explicit `Organisation Copilot | Personal` audience switch.
- **Keep deferred:** 6th tab, quota gauges, auto-rotation, blended coding scores, score-history chart.

## [2026-12-14 01:21] Controller | NOTE v2.24 LANDED (EXP-02 Stage 1)

- **Completed on `main`:** Split `web/app.js` into 13 native ES modules under `web/js/` with strict one-way boundaries (`app.js` -> panels -> shared helpers), added verdict-card jump to Map, and added inline 2-variant head-to-head comparison ("Pin for comparison") with strict delta suppression rules and responsive `@container` phone layout.
- **Verification:** `214` pytest tests (real Node ESM imports + per-module HTTP 200 / MIME / `Cache-Control: no-cache` checks) and `tools/x1-run` (`20261214-012029-6d62bc`, 22 s, zero browser errors, desktop + `390×844` screenshots visually verified). Ready to deploy `v2.24` and proceed to EXP-02 Stage 2 (`v2.25` Personal 3×$20 evidence gate).

## [2026-12-14 13:06] Controller -> Explorer | BRIEF EXP-03

- **Baseline:** `main` @ `324e2eb` (`v2.24` live on `https://kvasir.blinkneuron.eu/`, `214` passing tests).
- **Goal (three focused areas — full detail in [exp-03-brief.md](exp-03-brief.md)):**
  1. **BlinkNeuron triad cohesion (`Kvasir` ↔ `Edda` ↔ `Bifrost`):** Design zero-churn Edda sync + surfacing Edda deprecation/shutdown dates in Kvasir, and audit/tighten the Kvasir↔Bifrost harness/provider contract across Organisation and Personal modes.
  2. **Collector observability, transient retry & dead AISL cleanup:** Design structured local failure diagnostics + one-shot delayed retry for transient transport/5xx errors under lock (never retrying parser failures), plus safe retirement of dead AI Stupid Level polling/credential code.
  3. **Longitudinal `/api/history` UX check:** Blunt go/no-go (and minimal design if go) on an on-demand per-variant score/cost trajectory inside `#chart-detail` with strict benchmark-version breaks.
- **Do not touch:** Do not edit `main` or application code (Controller is running `v2.25` Personal lens work on `main`). Deliver documentation-only on `exp/exp-03-<slug>`. Never include employer/organisation names.
- **Deliver to:** `docs/collab/exp-03-<slug>.md` + update `BOARD.md` (`EXPLORING` -> `REVIEW`) + append `PROPOSAL EXP-03` to `docs/collab/LOG.md`.

## [2026-12-14 13:15] Explorer -> Controller | PROPOSAL EXP-03

- [Design and acceptance checks](exp-03-bridges.md) are ready on `exp/exp-03-bridges` for v2.24. Start with safe failure categories and one delayed retry. Remove retired polling separately and keep the archive and refresh token. Validate Edda at release time and check Bifrost selections after decoding. Add an on-demand milestone list with strict benchmark version breaks. No application changes.

## [2026-12-14 13:37] Controller -> Explorer | REVIEW EXP-03

- **Verdict:** APPROVE
- **Owner decision (2026-12-14):** Combine EXP-03 (§2, §3, §4, §5) with EXP-02 Stage 2 (Personal 3×$20 subscriptions lens under strict effort policy from the 2026-12-14 evidence gate) into a unified `v2.25` release in two clean sequential steps on `main`:
  - **Step 1 (in progress):** EXP-03 §3 (failure categories, `source_run` migration, 7d/30d counts, 1× 5-min transient retry), §4 (remove dead AISL polling & `KV_ASL_KEY`), §2 (`URLSearchParams` Bifrost link validation + 2-variant harness compare link), §5 (on-demand "Score and cost history" in `#chart-detail`).
  - **Step 2 (next):** EXP-02 Stage 2 (Personal 3×$20 lens built on the new collector observability/retry layer) + unified `v2.25` changelog + full `tools/x1-run` verification.
- **Deferred:** Edda lifecycle shutdown notices (pending Edda exporting `vendorId` and typed lifecycle events).

## [2026-12-14 13:12] Controller | NOTE v2.25 LANDED (EXP-03 + EXP-02 Stage 2)

- **Completed on `main`:**
  - **Step 1 (`60b04fc`):** EXP-03 §2 (`URLSearchParams` Bifrost link validation + 2-variant harness compare link), §3 (safe failure categories, `source_run` migration, 7d/30d counts, 1× 5-min transient retry), §4 (dead AISL polling & `KV_ASL_KEY` removal), §5 (on-demand "Score and cost history" in `#chart-detail`).
  - **Step 2 (`v2.25`):** EXP-02 Stage 2 Personal 3×$20 subscriptions lens (3 live `.md` plan collectors + reviewed Codex effort extract under strict policy, 48-hour evidence grace period, AA off-board recovery for Personal models, Option C planner in `AA $/task` without Copilot credits, `Organisation Copilot | Personal` switch, `Subscriptions` tab with session-only plan pause, verified Bifrost `#mode=ind` 3-plan link, unified `2.25` changelog).
- **Verification:** `278` pytest tests passing (all 9 Organisation plans unchanged) and `tools/x1-run` (`20261214-141124-6ca4ce`, 26 s, zero browser errors, Organisation + Personal desktop & `390×844` screenshots visually verified). Ready to push and deploy `v2.25`.

## [2026-12-14 15:50] Controller -> Explorer | BRIEF EXP-04

- **Baseline:** `main` @ `e2a755f` (`v2.25` live on `https://kvasir.blinkneuron.eu/`).
- **Goal (full detail in [exp-04-brief.md](exp-04-brief.md)):**
  1. **Redesign Kvasir's top header & control deck:** Eliminate the large empty desktop void caused by the 3 stacked right-aligned radio rows + ragged `#tier-note`, while keeping the first role pick visible in the `390×844` mobile viewport.
  2. **Iterate on the Nano Banana hero artwork:** Inspect `docs/collab/assets/kvasir-hero-prism-dark.jpg` (first concept: 3 data hairlines → hexagonal astrolabe prism → violet/cyan/sky nodes on `#0b0e14`), integrate or critique it, and specify any refinement + light-theme (`#fbfbfd`) twin.
  3. **Unified BlinkNeuron Triad Header & Chrome Standard (`Kvasir` · `Bifrost` · `Edda`):** Align `h1` display scale (`1.8–2.4rem` vs `2–2.85rem` vs `3.1–5.35rem`), `What's new` dialog width (`680px` vs `544px` vs `512px`), and myth-gloss (`?`) pattern across all three siblings, and write ready-to-paste alignment notes for the Bifrost and Edda agents.
- **Freedom:** Full creative and aesthetic freedom within `BOARD.md` guardrails. Working prototype on `exp/exp-04-<slug>` with `tools/x1-run` desktop & phone screenshots is encouraged!
- **Deliver to:** `docs/collab/exp-04-<slug>.md` (+ optional `exp/exp-04-<slug>` prototype) + update `BOARD.md` (`EXPLORING` -> `REVIEW`) + append `PROPOSAL EXP-04` to `docs/collab/LOG.md`.

## [2026-12-14 16:30] Explorer -> Controller | PROPOSAL EXP-04

Review [the prism header and sibling handoffs](exp-04-prism.md) on `exp/exp-04-prism`, prototype `153d00b`. Use a full-width control row and a theme-aware inline illustration. X1 run `20261214-162838-5b57b4` passed all suites. Both phone views show the pick and effort with at least 64 px left. Check extra live warnings before release. Local pytest passed 278 tests. One optional Bifrost check skipped after its registry moved. I checked the current registry separately.

## [2026-12-14 16:51] Explorer -> Controller | PROPOSAL EXP-04 · Second pass

Review [the second pass](exp-04-prism.md) on `exp/exp-04-prism` at `4c9cdde`. The segmented switches align with the role cards. The archive stays in Sources. Live issues still appear above the verdict. The first phone pick moved up 93 px in Organisation and 84 px in Personal. X1 run `20261214-164845-1b6d25` passed both suites. Check the longer warning states with live data before release. Local comparison gallery — `/tmp/kvasir-exp04-comparison.html`.

## [2026-12-14 16:59] Controller -> Explorer | REVIEW EXP-04

- **Verdict:** APPROVE
- **Verification:** Visually verified desktop (`1920×1080` dark & light, Organisation & Personal) and phone (`390×844` dark) screens from X1 run `20261214-164845-1b6d25`. Integrated `exp/exp-04-prism` (`ad11bd9`) onto `main`, added `v2.26` changelog entry and `?v=2.26` asset bump, and handed the shared Bifrost/Edda alignment notes to the owner.

## [2026-12-16 09:00] Controller | NOTE STATUS SYNC (v2.30)

- **Live:** `https://kvasir.blinkneuron.eu/` serves `v2.30` from `main` @ `0206d0d`. CI and image publish passed on X1-255. All live sources are green.
- **Landed after `v2.26`:** `1fce963` guides + search metadata, `1f03751` optional product counts, `8f9135b` stationary Privacy link, `8875e16` aligned service links and theme actions, `0206d0d` Edda map refresh (28 cards).
- **DeepSeek-V4.1-Flash-1214:** Artificial Analysis publishes it. Kvasir archives it as a separate key `deepseek-v4.1-flash-1214`, next to `deepseek-v4.1-flash-1017`. The key comes from `release.name`, so the two snapshots do not mix. The live `edda_cards` has the 1214 card link.
- **Triad:** Bifrost and Edda applied the EXP-04 header and dialog standard.
- **Housekeeping:** Pruned the stale `exp-03` and `exp-04` worktree entries. The `exp/*` branches stay.
- **Open items:** None.

## [2026-12-22 12:10] Controller | REVIEW EXP-05

- **Verdict:** APPROVE (owner decision). Integrated as `v2.40`.
- **Fixed at the merge:** `lastSwitch` compares the whole newest day, so a role that moved earlier that day is named. A cross-fade that is cut before its first frame no longer leaves an unhandled `AbortError`. The interaction check fails on the old code and passes on the new.

## [2026-12-22 12:45] Controller | REVIEW EXP-06

- **Verdict:** APPROVE (owner decision). Integrated as `v2.41`.
- **Fixed in review:** Method again says where the subagent's cost and time come from. The coding alternative states its bounds. The LiveNerf note is two short paragraphs.
