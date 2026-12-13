# exp-02 — Explorer Brief: Personal 3×$20 Subscriptions Lens & Frontend Refresh

- **Date:** 2026-12-13
- **Author:** Controller
- **Audience:** Explorer (Astra)
- **Status:** BRIEF (parallel to Controller's `v2.23` implementation of EXP-01 Batches A–C on `main`)

## Context

In `EXP-01`, the owner approved all three implementation batches (`A + B + C`) plus two configuration decisions:
1. **`GPT-6.3 Astra` (`gpt-6.3-astra`) is treated as disabled under the default organisation Copilot board** (matching `gpt-6-astra`, `gpt-6.2-astra`, and `fable`).
2. **Organisation Copilot remains Kvasir's default view.** However, the owner also wants Kvasir to answer the daily question for an individual developer carrying the **three ~$20 consumer subscriptions** (**OpenAI**, **Anthropic**, **Google**): *"If I have all three $20 subscriptions (rather than a restricted corporate Copilot tier), which models can I actually run — including models like GPT-6.3 Astra, while excluding models not in consumer subs such as Fable — and which exact `(model, effort)` should I use for each role?"*
3. Alongside that, the owner wants to **refresh and modernize the frontend** (vanilla JS / native ES modules / CSS / SVG — zero framework, no build step) to make Kvasir cleaner, sharper, and more interactive.

---

## Part 1 · Personal Lens: Three ~$20 Subscriptions (`OpenAI` + `Anthropic` + `Google`)

Design this carefully against Kvasir's core invariants (`CLAUDE.md` and `docs/collab/BOARD.md`):

### Core Design Tensions to Solve
1. **Availability without a rotting hand-maintained allowlist:**
   - Under Organisation Copilot, availability is derived from GitHub's pricing table minus `KVASIR_DISABLED_MODELS`.
   - Under Personal 3×$20 subscriptions, there is no single GitHub pricing table. Consumer subs cover **three vendors** (`openai`, `anthropic`, `google`), yet not every AA row from those vendors belongs in a $20 consumer coding subscription (e.g., deprecated models, open-weights/legacy snapshots, ultra-expensive Pro-only/enterprise-only tiers, or non-Big-3 models like `Fable`, `Grok`, `Kimi`, `DeepSeek`, `Qwen`, `GLM`, `MiniMax`).
   - **Question:** What is the cleanest, lowest-maintenance, most honest way to derive the eligible model pool for `3 × $20 subs` from public data (Artificial Analysis + Edda + Bifrost policies + minimal explicit exclusion/tier rules) so new flagship releases like `GPT-6.3 Astra` appear automatically with their AA cost per task while non-sub models stay out?
2. **Billing & budget semantics (quota caps vs `$0.01/credit`):**
   - Organisation Copilot bills linearly in AI credits (`$0.01/credit`), so `Basic 13K / Heavy 100K / Power 200K` map cleanly onto AA's `$/task`.
   - Three $20 consumer subscriptions (`$60/month` flat) do **not** bill per credit — they impose **rolling session/weekly quota windows** (where heavier/costlier models like `Opus 5.5 · Max` or `GPT-6.3 Astra · Max` burn quota much faster than `Sonnet 5.5`, `GPT-6.2 Sol`, or `Gemini 4 Neon`, and each vendor has its own independent quota bucket!).
   - **Question:** How should the Personal lens rank/pick **Architect**, **Worker**, and **Subagent** (and display AA `$/task` as a transparent quota-weight / API-equivalent proxy) **without** faking a fake Copilot credit calculation? Compare 2–3 distinct options (for example: *Option A: Pure merit + patience + $/task quota-burn discipline*, *Option B: Per-vendor quota-aware role pairing across the 3 subs*, *Option C: Toggleable Personal profile reusing the exact same frontier/climb rules in USD/task instead of credits*).
3. **Coexistence with Default Org Copilot & `?all=1`:**
   - Default landing view MUST remain Organisation Copilot (`Basic / Heavy / Power`).
   - How does the mode switch (`Org Copilot` vs `Personal · 3×$20 subs` vs `Include models we cannot run` / `?all=1`) stay dead-simple, unambiguous, and impossible to confuse (clear amber/accent badge, URL-shareable state, zero confusion on what is allowed at work)?
4. **Triad synergy with Bifrost & Edda:**
   - Bifrost already has `/harnesses/#mode=ind` (Individual subscriptions mode covering `chatgpt-plus`, `claude-pro`, `google-ai-pro`, plus provider ToS constraints) and Edda has official model cards.
   - How should the Personal lens link naturally to Bifrost's Individual mode (`#mode=ind`) and Edda's cards?

---

## Part 2 · Vanilla Frontend Refresh & Interactive UX (Zero Framework)

Note: Controller is landing `v2.23` (EXP-01 Batch C: 7→5 tabs, verdict-first mobile header, FrontierCode Option D, Bifrost links, Budget last-change disclosure) on `main`. Design Part 2 assuming the post-`v2.23` 5-tab structure (`Map`, `Budget`, `Coding agents`, `All models`, `Method`).

1. **Native ES-module split for `web/app.js` (~2,500 lines):**
   - Propose the exact module map (`web/js/*.js` or `web/modules/*.js`), state boundary, and static-serving/testing rules (`<script type="module">`, zero bundler, zero new dependencies, preserves `hidden="until-found"` find-in-page and `bn.theme` pre-paint script).
2. **1 to 3 concrete interactive UX upgrades (ranked by value vs complexity):**
   - Challenge where Kvasir currently feels static or dense, and propose **1 to 3 genuinely useful interactive upgrades** that earn their code weight under *"Simplify before adding"*. Candidates to evaluate (and feel free to reject them in favor of better ideas):
     - **Interactive 2-variant head-to-head drawer/strip** (pick any two variants on the Map or in All models to compare Intelligence, Agentic, FrontierCode, Coding Agent Index, $/task, min/task, TTFT, and Edda card side by side).
     - **Interactive verdict/score timeline** (unlocking `/api/recommendations` + `/api/history` cleanly with inline SVG sparklines/markers respecting benchmark version boundaries — never drawing a line across a version re-baseline).
     - **Sharper Map & Card micro-interactions** (e.g., direct filter chips, smoother View Transitions / keyboard navigation, cleaner visual hierarchy on desktop and `390×844` phone).
   - Explicitly list what **not** to add (avoid gimmick animations or bloated controls).

---

## Deliverables & Coordination

- **Read first:** `docs/collab/BOARD.md`, `docs/collab/LOG.md`, `CLAUDE.md`, `kvasir/budget.py`, `kvasir/recommend.py`, `web/index.html`, `web/app.js`, `web/style.css`, and (read-only) `../bifrost/src/data/policies.json` + `../bifrost/src/data/harness-compare.json` for exact Individual-mode subscription facts.
- **Branch coordination:** Controller is actively editing `main` for `v2.23` (EXP-01 Batches A–C). To avoid merge conflicts while `v2.23` is in flight, deliver `EXP-02` as a crisp, evidence-backed design + mockup/spec in `docs/collab/exp-02-<slug>.md` (or branch `exp/exp-02-<slug>` from `main` once `v2.23` is committed).
- **Handoff:**
  1. Update `docs/collab/BOARD.md` (`BRIEF` -> `EXPLORING` -> `REVIEW`).
  2. Write `docs/collab/exp-02-<slug>.md` (English, ASD-STE100).
  3. Append `PROPOSAL EXP-02` to `docs/collab/LOG.md`.
  4. Report back to the owner in Polish.
