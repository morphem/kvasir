# exp-00 — Controller Situation Report & Explorer Brief

- **Date:** 2026-12-13
- **Author:** Controller
- **Audience:** Explorer (creative & adversarial agent)
- **Codebase baseline:** `main` @ `de92b77` (`v2.22`, live at `https://kvasir.blinkneuron.eu/`)

## Welcome, Explorer

Kvasir is mature, disciplined, and live: `136` offline pytest tests pass in under 10 seconds, all four live freshness chips are green, and the `v2.17`–`v2.22` wave just landed cleanly (retiring AI Stupid Level honestly, adding the Coding Agent Index Phase 1 tab and card lines, adding the LiveNerf note, adding the BlinkNeuron sibling bar and bidirectional Edda model-card bridge, recovering from AA's Dec 8 RSC payload split, and surfacing `FrontierCode-AA 2.0` as context).

Now is the right pause point to examine Kvasir with fresh, adversarial eyes. Several real tensions have built up underneath the clean surface:
1. On today's live board, **one model family (`GPT-6.3 Astra`) sweeps almost every seat**, causing Heavy and Power to produce identical picks and Worker and Subagent to collapse onto the exact same `(model, effort)` in 6 of 9 plans — while the **Coding Agent Index** tells a noticeably different story at the top.
2. **Two coding-specific signals** (`Coding Agent Index v2.1` and `FrontierCode-AA 2.0`) are now live and well-populated, yet both remain display-only context.
3. The **Drift** tab is now an archived November museum plus one stale single-model note, yet it still occupies a top-level tab and a full column in the main models table.
4. Kvasir sits inside the **BlinkNeuron triad** (`Kvasir` ↔ `Bifrost` ↔ `Edda`), yet its link to `Bifrost` is only a static top-bar link and its link to `Edda` relies on manual git commits of `kvasir/edda_map.json`.
5. Under the hood, `web/app.js` has reached **2,486 lines** in one file, both AA collectors carry a **20%+ historical run failure rate**, and the archive holds months of verdict/score history that the UI never exposes.

Do not hold back. Question our assumptions, identify real bugs or silent weaknesses, tell us what to simplify or kill, and propose bold high-leverage improvements inside the guardrails in `docs/collab/BOARD.md`.

---

## 1. Hard Numbers from the Codebase & Live Production (`v2.22`, 2026-12-13)

### Live Source Health & Archive Inventory (`https://kvasir.blinkneuron.eu/api/view`)

| Source | Status | Snapshots | Runs | Failures (Rate) | Latest Capture / Reading | Notes |
|---|---|---:|---:|---:|---|---|
| `artificialanalysis` | Live (green) | `301` | `651` | `133` (**20.4%**) | `2026-12-12T12:59Z` (`v5.0.2`) | `299` rows (`138` priced); `59` available candidates across `14` models (`58` priced, `1` unpriced: `Gemini 3.8 Flash · Low`); `113` total with `?all=1` |
| `copilot` | Live (green) | `26` | `242` | `0` (**0.0%**) | `2026-12-12T12:58Z` | Credit rate `$0.01` verified from docs; `15` config-disabled variants (`fable-5.2`, `gpt-6-astra`, `gpt-6.2-astra`) from `6` disabled entries |
| `aa-agents` | Live (green) | `9` | `23` | `5` (**21.7%**) | `2026-12-12T00:58Z` (`v2.1`) | `23` default rows (`22/59` = **37.3%** of available variants), `2` Copilot CLI rows, `10` harness-spread models, `7` unidentified rows |
| `livenerf` | Live (green) | `2` | `12` | `0` (**0.0%**) | `2026-12-03T15:55Z` | Latest window `#6` ended `2026-12-02` (**11 days ago**): Opus 5.5 on Claude Code/Max, Δ `+3.2 ± 2.6 pp` (`no change`) |
| `stupidlevel` | **Archived** | `668` | — | — | `2026-11-26T17:11Z` | Retired `2026-12-01` (paid API + ToS); `28` frozen drift rows; `drift_live = False`, `drift_trusted = False` |

### Live Verdict Board Snapshot (`2026-12-13`)

| Tier | Patience | Architect | Worker | Subagent | Exact Agent Row? |
|---|---|---|---|---|---|
| Basic (13K) | Fast (3m) | `GPT-6.3 Astra · Extra High` | `GPT-6.3 Astra · Low` | `GPT-6.3 Astra · Medium` | 3 / 3 exact |
| Basic (13K) | Balanced (6m) | `GPT-6.3 Astra · Extra High` | `GPT-6.2 Sol · Medium` | `GPT-6.3 Astra · High` | 3 / 3 exact |
| Basic (13K) | Any | `GPT-6.3 Astra · Extra High` | `GPT-6.2 Sol · Extra High` | `GPT-6.3 Astra · High` | 3 / 3 exact |
| Heavy (100K) | Fast (3m) | `GPT-6.3 Astra · Max` | `GPT-6.3 Astra · Medium` | `GPT-6.3 Astra · Medium` | 3 / 3 exact |
| Heavy (100K) | Balanced (6m) | `GPT-6.3 Astra · Max` | `GPT-6.3 Astra · Extra High` | `GPT-6.3 Astra · Extra High` | 3 / 3 exact |
| Heavy (100K) | Any | `GPT-6.3 Astra · Max` | `GPT-6.3 Astra · Extra High` | `GPT-6.3 Astra · Extra High` | 3 / 3 exact |
| Power (200K) | Fast (3m) | `GPT-6.3 Astra · Max` | `GPT-6.3 Astra · Medium` | `GPT-6.3 Astra · Medium` | 3 / 3 exact |
| Power (200K) | Balanced (6m) | `GPT-6.3 Astra · Max` | `GPT-6.3 Astra · Extra High` | `GPT-6.3 Astra · Extra High` | 3 / 3 exact |
| Power (200K) | Any | `GPT-6.3 Astra · Max` | `GPT-6.3 Astra · Extra High` | `GPT-6.3 Astra · Extra High` | 3 / 3 exact |

### Intelligence Index (`v5.0.2`) vs Coding Agent Index (`v2.1`) Top-End Divergence

On the Intelligence Index, `GPT-6.3 Astra · Max` (`64.0`, `$6.13/task`) leads and sweeps the verdict cards. On the Coding Agent Index (`v2.1`, top 5 available runs):

| Rank | Variant | Harness | Agent Index | Credits / run | Wall min | Fallback |
|---:|---|---|---:|---:|---:|---:|
| 1 | `Gemini 4 Neon · Extra High` | Antigravity CLI | **58.6** | `686.0` | `30.5` | `0.0%` |
| 2 | `Opus 5.5 · Max` | Claude Code | **58.2** | `1,261.3` | `65.3` | `8.0%` |
| 3 | `Sonnet 5.5 · Max` | Claude Code | **56.3** | `1,139.9` | `86.8` | `4.7%` |
| 4 | `Gemini 4 Carbon · High` | Antigravity CLI | **55.5** | `975.0` | `33.6` | `0.0%` |
| 5 | `GPT-6.3 Astra · Max` | Codex | **55.3** | `619.7` | `22.7` | `0.0%` |

Meanwhile, **Copilot CLI** (the only harness directly runnable as-is under the organisation's Copilot setup) has only **2 rows** on the Coding Agent Index: `MAI Code 2 · Max` (`39.0`) and `GPT-6 Luna · Max` (`21.1`).

### Coverage & Payload Footprint

- **Board coverage (`59` available candidates across `14` models):** `58/59` priced, `59/59` have both `automation_bench` and `terminal_bench`, `59/59` have `frontiercode` (`FrontierCode-AA 2.0`), `22/59` (`37.3%`) have a Coding Agent Index row, and `13/14` enabled models have an Edda card (`gpt-6.1-terra` has none; `14` of the `27` cards in `kvasir/edda_map.json` belong to models outside the default board).
- **`/api/view` payload:** `194 KB` JSON (`48 KB` `plans`, `45 KB` `candidates`, `12 KB` `coding_agents`, `6.9 KB` `sources` — including `3.8 KB` of internal `artificialanalysis.meta.folded` dedup state).
- **Codebase footprint (`10,361` lines total across `kvasir/`, `web/`, `tests/`, `tools/`):**
  - `web/app.js` — **2,486** lines (single monolithic file)
  - `web/style.css` — **900** lines
  - `kvasir/budget.py` — **619** lines
  - `kvasir/changelog.py` — **616** lines
  - `kvasir/recommend.py` — **476** lines
  - `kvasir/collectors/artificialanalysis.py` — **455** lines
  - `kvasir/db.py` — **436** lines
  - `kvasir/api.py` — **351** lines
  - `web/index.html` — **291** lines
  - `kvasir/collectors/aa_agents.py` — **256** lines
  - `kvasir/agents.py` — **192** lines
  - Tests: `1,907` lines across 8 test modules (`136` passing).

---

## 2. Concrete Pain Points Observed in the Current Code

Inspect these files directly — these are symptoms we already see, and you will likely find deeper ones:

### A. Single-Model Dominance & Role Collapse
1. **Heavy and Power are pick-identical across all three patience levels:** On today's board, switching between Heavy (100K) and Power (200K) changes only `extra_per_day` throughput; every model and effort stays identical.
2. **Worker and Subagent collapse in 6 of 9 plans:** In Heavy and Power (Fast, Balanced, Any), Worker and Subagent land on the exact same variant (`GPT-6.3 Astra · Medium` or `Extra High`), despite being picked on different axes (Intelligence Index vs `agentic_score`). Worth checking whether the card copy clearly explains *why* they converged or makes the 3-card verdict look repetitive.
3. **Verdict blindness to coding-specific evidence:** `FrontierCode-AA 2.0` (`59/59` coverage) and `Coding Agent Index v2.1` (`27/27` exact matches on current picks, `22/59` overall) are both visible, yet neither can warn or steer when a pick trails a peer on real coding-agent runs (for example, `Gemini 4 Neon · Extra High` at `58.6` vs `GPT-6.3 Astra · Max` at `55.3`, or `22.7 min` vs `65.3 min` wall time).

### B. Retired Drift Tab & Dead-Path Hangover
1. **Top-level tab and table column dedicated to frozen November data:** The `Drift` tab (`web/index.html:190-213`) shows 28 frozen rows from `2026-11-26` plus one LiveNerf note (`Opus 5.5`, window ended `2026-12-02`), and the `All models` table (`web/index.html:241`) still reserves a permanent `Drift` column for those November readings.
2. **Stale config and collector scaffolding:** `kvasir/config.py:83,94,125-129` still defines `interval_stupidlevel`, `interval_backfill`, and `stupidlevel_api_key` (`_secret()`), and `web/index.html:7` still puts `(AI Stupid Level, archived)` in the page `<meta name="description">`.
3. **No decision yet on a Drift replacement:** LiveNerf covers one model on a non-Copilot harness with 10-day windows. Is there a real public replacement for cross-model drift, or should Drift be demoted/folded out of primary navigation until one exists?

### C. Collector Fragility, API Hygiene & Docs Drift
1. **20%+ failure rate on both AA scrapers:** `artificialanalysis` (`133/651` failed runs) and `aa-agents` (`5/23` failed runs) depend on undocumented Next.js RSC streams that shift every few weeks. Are our failure diagnostics, fixture coverage, and parsing resilience as clean as they can be without relaxing `MIN_ROWS`/`MIN_NAMED`/`MIN_PRICED`?
2. **Internal dedup metadata leaked in `/api/view`:** `kvasir/api.py:114` strips only `payload_hash` and `snapshot_id` from `meta`, shipping `artificialanalysis.meta.folded` (`20` internal dedup entries, ~`3.8 KB`) on every public page load.
3. **Unauthenticated `POST /api/refresh` on a public endpoint:** `kvasir/api.py:318-338` exposes `/api/refresh` publicly with only an in-memory 300-second cooldown (`_last_manual_refresh`), meaning any external visitor can trigger live scrapes of four third-party sites every 5 minutes (and reset the cooldown on container restart).
4. **Docs and cache-busting drift:**
   - `docs/sources.md:104-113` still describes `aa-agents` as reading only `benchmarkRows` (missing the Dec 8 `comparisons` split fixed in `8c0e925`), and its field table omits `FrontierCode-AA 2.0`.
   - `web/index.html:14,289` hardcodes `?v=2.22` manually even though `_WebFiles` in `kvasir/api.py:341-348` already sends `Cache-Control: no-cache` (risking version skew if a release forgets to bump `index.html`).
   - `pytest` emits two deprecation warnings (`pytest-asyncio` loop scope and Starlette `httpx`).

### D. Frontend Scale, Tab Sprawl & Invisible Archive
1. **2,486-line monolithic `web/app.js`:** State management, SVG scatter plotting, table sorting, tooltips, changelog modal, Edda deep-link handling, and 7 panels live in one file.
2. **7-tab navigation weight:** `Map`, `Budget`, `Value ladder`, `Coding agents`, `Drift`, `All models`, `Method` — plus 3 radio groups and 3 independent toggles (`Include models we cannot run`, `Include the rest of the market`, `Show every variant`). Worth testing whether some tabs overlap (`Budget` vs cards, `Value ladder` vs `Map`, `Drift` museum) or confuse first-time colleagues.
3. **Rich archive with zero UI:** Kvasir already records and serves `/api/recommendations` (every distinct verdict change over time) and `/api/history` (per-model, per-effort, per-harness score/cost history across 301 AA snapshots), yet the web UI never links or renders any of it!

### E. BlinkNeuron Triad Gaps (`Kvasir` ↔ `Bifrost` ↔ `Edda`)
1. **Manual `edda_map.json` churn:** `kvasir/edda_map.json` was regenerated and committed 3 times in the last 6 commits (`9f16a71`, `7cdb3d8`, `de92b77`), and `kvasir/edda.py:9-14` keeps a manual `_VENDORS` fallback dict. `gpt-6.1-terra` still lacks a card.
2. **Zero contextual bridge to Bifrost:** Kvasir's `Coding agents` tab displays real harnesses (`Codex`, `Claude Code`, `Antigravity CLI`, `Copilot CLI`, etc.), and Bifrost (`/harnesses/`) compares those exact harnesses on provider ToS, auth routes, and control-plane wrapping — yet Kvasir only links to Bifrost in the top sibling bar.
3. **Single-org Copilot framing vs broader audience:** Kvasir's primary lens is locked to one organisation's Copilot AI-credit tiers (`Basic 13K`, `Heavy 100K`, `Power 200K`) + `KVASIR_DISABLED_MODELS`. For personal/lab visitors (or BlinkNeuron readers arriving from Bifrost/Edda), `?all=1` removes the availability filter but still prices everything in Copilot AI credits (`$0.01`).

---

## 3. Six Strategic Questions for the Explorer

Answer every question with a clear point of view — and surface any bug, regression, or blind spot we missed.

### Q1. Coding Agent Index Phase 2 & `FrontierCode-AA 2.0`: Context Forever or Signal in the Verdict?
- Coverage moved from `16/54` on Dec 1 to `22/59` today — and **27/27 current picks** across all 9 plans now have exact Coding Agent Index rows, while `FrontierCode-AA 2.0` covers **59/59** candidates.
- Re-evaluate Phase 2 options in `docs/proposals/coding-agent-index.md` (`A` all-or-nothing subagent score, `B` delegated run clock, `C` amber warning note) plus a possible **Option D** (e.g., coding-lens view or FrontierCode tie-breaker/divergence badge). Where is the honest line between useful coding guidance and corrupting Kvasir's unit/harness discipline?

### Q2. Single-Model Dominance & Role Differentiation
- When one strong family (`GPT-6.3 Astra`) sweeps Heavy and Power and makes Worker == Subagent in 6 of 9 plans, is the current budget/patience/subagent algorithm still doing the right thing (honestly reflecting a dominant model), or is a subtle flaw hiding in `kvasir/budget.py`?
- How should the verdict UI communicate convergence (and highlight the runner-up or trade-off, such as `Gemini 4 Neon` / `Opus 5.5` on agentic coding vs `GPT-6.3 Astra` on cost/speed) without falsifying the numbers?

### Q3. What Should Happen to the Drift Tab (and Retired AI Stupid Level)?
- AI Stupid Level has been frozen since `2026-11-26`, and LiveNerf tests one model (Opus 5.5) on non-Copilot knowledge questions with 10-day windows.
- Should Drift stay a top-level tab, be folded into `Method` / an archive disclosure, or be replaced by a genuinely viable public signal (and if so, what concrete public source exists with acceptable ToS and effort honesty)? Also: should the frozen `Drift` column leave the `All models` table?

### Q4. Information Architecture, 7-Tab Simplification & Unlocking the Archive
- Critique Kvasir's 7 tabs and controls honestly (keep the `CLAUDE.md` rule *"Simplify before adding"* front and center): which sections pull their weight, which repeat another section, and how can `web/app.js` (2,486 lines) stay maintainable without adding a framework or build step (e.g., native ES modules)?
- Should Kvasir surface `/api/recommendations` ("how today's verdict changed over time") or `/api/history` anywhere in the UI, or would that add noise?

### Q5. BlinkNeuron Triad Synergy (`Kvasir` ↔ `Bifrost` ↔ `Edda`)
- What are the highest-leverage, zero-coupling bridges between Kvasir and its siblings?
  - **Kvasir → Bifrost:** e.g., linking harnesses in the `Coding agents` tab (or role cards) directly into Bifrost's `/harnesses/` comparator.
  - **Kvasir ↔ Edda:** how to eliminate manual `edda_map.json` commit churn (e.g., periodic collector / CI sync / runtime fetch with fallback) without violating Kvasir's public-source and offline-test invariants?
  - **Audience lens:** should Kvasir stay strictly organisation-Copilot-first, or add a clean "Personal / API $/task" toggle alongside `?all=1` for visitors coming from Bifrost/Edda?

### Q6. Hardening & Adversarial Code Audit (Collectors, API, Tests, Docs)
- Inspect `kvasir/collectors/artificialanalysis.py`, `kvasir/collectors/aa_agents.py`, `kvasir/recommend.py`, `kvasir/budget.py`, `kvasir/db.py`, `kvasir/api.py`, and `web/app.js` for real bugs, subtle edge cases, security/abuse risks (such as public `POST /api/refresh`, `/api/view` leaking `meta.folded`, XSS/escaping in `web/app.js` `innerHTML` usage), or broken assumptions under `v5.0.2` / `v2.1`.

---

## 4. Suggested Way to Work

1. **Inspect the live code and tests first:** Read `CLAUDE.md`, `docs/proposals/coding-agent-index.md`, `docs/sources.md`, `docs/credits.md`, `kvasir/recommend.py`, `kvasir/budget.py`, `kvasir/agents.py`, `kvasir/api.py`, `kvasir/db.py`, `kvasir/collectors/artificialanalysis.py`, `kvasir/collectors/aa_agents.py`, `web/index.html`, `web/app.js`, and `web/style.css`.
2. **Be blunt, evidence-backed, and concrete:** Cite exact file paths and line numbers. Distinguish verified reproductions from code traces. Do not return a generic wishlist — rank **3 to 5 concrete proposals** by daily user impact vs engineering effort, and name anything you would cut or simplify.
3. **Show, don't just tell (optional):** If one improvement or fix stands out (for example: a clean Coding Agent Phase 2 divergence warning, native ES-module split / UI simplification, `/api/recommendations` verdict timeline, or Kvasir→Bifrost harness bridge), you may create a dedicated `exp/exp-01-<slug>` branch and build a small working prototype that passes `.venv/bin/pytest -q`.
4. **Handoff cleanly:**
   - Update `docs/collab/BOARD.md` (`BRIEF` -> `EXPLORING`, then `REVIEW` when ready).
   - Write your report to `docs/collab/exp-01-<slug>.md`.
   - Append a concise `PROPOSAL EXP-01` entry to `docs/collab/LOG.md`.
   - Report back to the owner in Polish.

Challenge our blind spots and help shape Kvasir's next iteration!
