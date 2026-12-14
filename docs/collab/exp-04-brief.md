# exp-04 — Explorer Brief: Kvasir Top-Bar Redesign, Hero Artwork & BlinkNeuron Triad Header Standard

- **Date:** 2026-12-14
- **Author:** Controller
- **Audience:** Explorer (Astra)
- **Baseline:** `main` @ `e2a755f` (`v2.25` live on `https://kvasir.blinkneuron.eu/`, `278` passing tests, 13 native ES modules under `web/js/`)

## Context & Visual Problem

After shipping `v2.25` (which added the `Audience` radio group above `Tier` and `Patience`), the owner captured a live desktop screenshot of Kvasir and flagged two aesthetic and structural issues across the BlinkNeuron ecosystem:

1. **Kvasir's top bar is unbalanced and wastes a large void on desktop:**
   - Top-left (`Kvasir ?` + tagline + `v2.25 · What's new`) is ~100 px tall.
   - Top-right stacks **three** right-aligned radio rows (`AUDIENCE` → `ORGANISATION AI CREDITS TIER` → `HOW LONG ONE LOOP MAY TAKE`) plus a 4-line right-aligned `#tier-note` paragraph (~300 px tall, ragged left edge).
   - That leaves a massive empty black void (~220 px × 800 px) under `Kvasir`, pushing the verdict cards down while looking awkward and unaligned.
2. **Header and chrome drift across the BlinkNeuron triad (`Kvasir` · `Bifrost` · `Edda`):**
   We measured the three sibling stylesheets directly (`web/style.css`, `../bifrost/src/styles/main.css`, `../edda/src/styles/main.css`):

| Element | Kvasir (`v2.25`) | Bifrost | Edda |
|---|---|---|---|
| Container width | `min(97.5rem, calc(100% - clamp(2rem, 5vw, 5rem)))` | Same (`97.5rem`) | Same (`97.5rem`) |
| Main `h1` size | `clamp(1.8rem, 4vw, 2.4rem)` | `clamp(3.1rem, 6.5vw, 5.35rem)` | `clamp(2rem, 3.2vw, 2.85rem)` |
| `What's new` dialog width | `min(680px, calc(100vw - 2rem))` (`42.5rem`) | `min(32rem, calc(100% - 2rem))` (`512px`) | `min(34rem, calc(100% - 2rem))` (`544px`) |
| Myth gloss (`?`) | Inline `?` superscript with hover/focus gloss card | None matching | None matching |
| Hero visual | None (empty space next to controls) | Full hero with Nano Banana artwork | Compact archive header |

---

## Hero Artwork Concept (Nano Banana — First Iteration)

Controller generated an initial lightweight dark-theme artwork concept via Nano Banana and saved it at:
- **[`docs/collab/assets/kvasir-hero-prism-dark.jpg`](assets/kvasir-hero-prism-dark.jpg)** (16:9, `#0b0e14` deep ink background, wide left negative space, three incoming data hairlines converging into a crystalline hexagonal astrolabe/prism lens, refracting into **violet** Architect, **cyan** Worker, and **sky blue** Subagent nodes; zero text).

Please inspect this image directly! Feel free to:
- integrate it (as a crisp, lightweight WebP/AVIF or cropped hero accent that never slows down first paint or overwhelms the verdicts),
- critique it and specify exact art-direction changes for a second Nano Banana pass + a matching **light-theme (`#fbfbfd` cool paper)** twin, or
- propose an alternative composition if a different framing serves the page better.

---

## Deliverables for `EXP-04`

Show full creative, visual, and architectural initiative inside the guardrails in `docs/collab/BOARD.md`:

### 1. Kvasir Top-Header & Control-Deck Redesign
- Eliminate the empty left void and ragged right-aligned stack on desktop (`1920×1080` and `1280×800`).
- Reorganize the 3 control groups (`Audience`, `Tier` / `Subscriptions` summary line, `Patience`) and `#tier-note` into a clean, aligned **Control Deck** (for example: compact hero band with Kvasir identity + subtle prism artwork on top, followed by one crisp horizontal control strip where all controls and notes align cleanly).
- Keep the **verdict-first `390×844` phone invariant**: the first role pick (`.pick-name`) MUST remain visible in the initial `390×844` viewport without scrolling, and zero horizontal overflow in both `Organisation Copilot` and `Personal` lenses.
- Respect dark (`#0b0e14`) and light (`#fbfbfd`) themes (`bn.theme`), reduced motion, forced colors, and zero-framework Baseline HTML/CSS.

### 2. Unified BlinkNeuron Triad Header & Chrome Standard (`Kvasir` · `Bifrost` · `Edda`)
- Inspect `../bifrost/index.html`, `../bifrost/src/styles/main.css`, `../edda/index.html`, and `../edda/src/styles/main.css` (read-only).
- Define **one concrete, shared BlinkNeuron Header & Chrome Spec** covering:
  - Unified masthead / sibling bar (`blinkneuron · Kvasir · Bifrost · Edda` + theme switch),
  - Unified display `h1` scale and tagline rhythm (so Kvasir, Bifrost, and Edda feel unmistakably like siblings without forcing identical page heights),
  - Consistent Norse-myth gloss (`?`) tooltip pattern across all three names (`Kvasir`, `Bifrost`, `Edda`),
  - Unified `What's new` / Changelog dialog width, header, and footer chrome,
  - Shared hero artwork guidelines (dark/light twins, seamless background blend, zero text, responsive hide/crop on phone).
- Include **two short, ready-to-paste handoff notes** (one for the **Bifrost** agent and one for the **Edda** agent) with exact CSS token/rule recommendations so the owner can align all three repos cleanly.

### 3. Working Prototype (Encouraged!)
- Create branch `exp/exp-04-<slug>` from `main` (`e2a755f` + this brief) and build a working prototype of the new Kvasir header, control deck, and hero artwork integration.
- Run `.venv/bin/pytest -q` and `tools/x1-run` so Controller and owner can review real desktop (`1920×1080`) and phone (`390×844`) dark & light screenshots side by side!

---

## Guardrails & Handoff

- **Do not touch:** Do not edit `main`, `../bifrost/`, `../edda/`, or production. Never include employer/organisation names. Keep zero-framework vanilla HTML/CSS/JS, Baseline features, and all 278 existing tests passing.
- **Deliver to:**
  1. `docs/collab/exp-04-<slug>.md` (design spec, artwork feedback/light-twin prompt, and ready-to-paste Bifrost + Edda alignment notes),
  2. Optional working prototype on `exp/exp-04-<slug>` with `tools/x1-run` screenshot paths,
  3. Update `docs/collab/BOARD.md` (`BRIEF` -> `EXPLORING` -> `REVIEW`) and append `PROPOSAL EXP-04` to `docs/collab/LOG.md`,
  4. Report back to the owner in Polish.
