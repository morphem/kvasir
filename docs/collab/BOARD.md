# Collaboration Board — Kvasir

## Current Goal
1. **Production (`v2.34`):** EXP-01 to EXP-04 are live, plus Gemini Helium / Antigravity parser fixes (`v2.31`), Edda map refresh to 29 models, top-bar Personal subscription switches persisted in `localStorage` (`v2.33`), and full documented ChatGPT Plus · Codex CLI effort lines (`v2.34`).
2. **Triad header standard:** Done. Bifrost and Edda use `--bn-display: clamp(2rem, 4vw, 3.25rem)` and the `36rem` `What's new` dialog.
3. **Next:** No open item. Wait for the owner to open EXP-05.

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
| EXP-04 | Kvasir top-header & control-deck redesign, Nano Banana hero artwork iteration, and unified BlinkNeuron triad header/chrome standard (`Kvasir` · `Bifrost` · `Edda`) | Explorer | APPROVED | [Prism prototype and shared header](exp-04-prism.md) |
| EXP-05 | Answer-first layout: verdict sentence, what changed, one card for a shared loop variant, point detail beside the chart | Explorer | APPROVED | [Prototype and measurements](exp-05-answer-first.md) |
| EXP-06 | Consistent tabs: model names link to Edda, Method as six rules, a true colour key, one text layout, readable accent text | Explorer | APPROVED | [Changes and findings](exp-06-consistent-tabs.md) |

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
- **2026-12-14:** EXP-04 second pass (`4c9cdde` / `ad11bd9`) approved and integrated as `v2.26`: 3-column segmented control deck aligned with role cards, theme-aware inline SVG prism, archived AISL chip moved into Sources (live alerts remain above verdict), and shared BlinkNeuron triad header standard (`--bn-display`, `--bn-news: 36rem`, `1.65rem` myth button).
- **2026-12-21:** Personal lens updated (`v2.31`–`v2.34`): three top-bar subscription switches saved in `localStorage` (`kvasir.paused`) with `Select at least one subscription` empty state; ChatGPT Plus · Codex CLI relaxed to Variant 1 (rule-based parsing of documented per-model efforts from `learn.chatgpt.com/docs/model-selection.md` + `models.md`, full `low..max` for `gpt-6.3-astra` verified by the owner on Plus, with transparent app/web caveat in UI copy).
- **2026-12-22:** EXP-05 approved and integrated as `v2.40`: the answer in one sentence, what changed last under it, one card for a variant in both loop roles, point detail beside the chart, Sources and the optional product counts in the footer.
- **2026-12-22:** EXP-06 approved and integrated as `v2.41`: a model's name links to its Edda card in every table, Method as six rules, a complete colour key, one text layout for the tabs with tables.
