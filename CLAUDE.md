# CLAUDE.md — working agreement for Kvasir

**Kvasir** is one page that answers a single question: *which agent do I start for this task,
today.* It merges two live sources — **Artificial Analysis** (Intelligence Index, cost per task
and time per task, always per effort level, all from the same runs) and **GitHub Copilot's
models-and-pricing docs** (what we can actually pick at work, and what it bills) — into three
roles: architect, worker, subagent, filled per AI-credit tier and per patience setting.
CursorBench scored the board until 2026-09-22; its archive stays readable. **AI Stupid Level**
(drift: is this model quietly getting worse) was polled until 2026-11-26, when its data API became
paid-only; it is in `RETIRED_SOURCES`, Method's "Archived drift" section shows its last reading with its date, and the
drift veto is off (`recommend.DRIFT_LIVE`). A replacement is a separate owner decision. Python + FastAPI + SQLite in a single container on Unraid,
served at `kvasir.blinkneuron.eu`. State is a SQLite archive under `/data`; there is no other
persistence and no external database. **Everything shipped is English — code, comments, docs,
commits and the page itself.** This is a deliberate, owner-approved exception to the ecosystem
rule that UI copy is Polish (`xreal/CONSTITUTION.md` §1): the page is shared with colleagues and
every source it quotes is English, so a Polish shell around English data would only add a
translation layer to maintain. Conversation with the owner stays Polish.

**Audience: one organisation, internally — and the page never names it.** The model board is
limited to what that organisation can actually start — sold by Copilot, and not in a disabled
family (`KVASIR_DISABLED_MODELS`) — and the budget layer works in its AI-credit tiers — Basic 13K,
Heavy 100K, Power 200K. Employer, client and project names stay off the page and out of this repo:
it is publicly reachable, so everything here has to be something public sources already say.
Company data, code and account details never appear, and must not start to.

Infra conventions (Unraid, appdata layout, SWAG, deploy doctrine) are owned by
`homelab/CLAUDE.md` and `xreal/CONSTITUTION.md`. This repo does not restate them.

## The one invariant that must never break

**No number is ever shown without the effort it was measured at, and no half-read source is ever
shown as data.** A benchmark score without its effort setting is not comparable to anything, and a
parser that returns 3 of 56 rows because a page changed shape would quietly turn this page into
confident nonsense. Both halves are pinned by tests: `test_every_tier_gets_a_pick_with_an_effort`
and `test_artificialanalysis_refuses_a_half_read_page` (plus the `MIN_ROWS` guard in every
collector, and `MIN_PRICED` in the Artificial Analysis one).
When a source breaks, the run log records the failure, the page keeps showing the last good
reading with its real age, and the freshness chip goes amber. Never "fix" a parser by relaxing
`MIN_ROWS`.

## Domain notes that bite

- **Money is integer micro-dollars** (`*_uusd`), never floats — same reason the ecosystem keeps PLN
  in grosze. Prices are per 1M tokens (Copilot) or per index task (Artificial Analysis); both get
  summed and diffed across months of snapshots. Convert at the edge, in `_usd()`.
- **The three sources spell every model differently** — `Claude Opus 5 (Adaptive Reasoning, Max
  Effort)` / `claude-opus-5` / `Claude Opus 5`, and older AA names put the version first (`Claude
  4.5 Haiku`). `naming.py` folds all of them into one key plus a separate effort, by rule, not
  by lookup table. A new model must land correctly without a code change; add to `ALIASES` only
  what the rules genuinely cannot reach.
- **Artificial Analysis is read from its RSC payload, not its JSON-LD.** The schema.org blocks
  carry only the top twenty of each chart. Since 2026-10-07 the `self.__next_f.push` stream is
  split: `/leaderboards/models` has every variant's numbers in one table, but no identity and no
  time per task; those are only on each variant's own page. A run reads the leaderboard and reads a
  page only for a slug the archive does not know, or for a priced variant whose score or cost
  moved (`needs_page`). Identity comes from the page — `release.name` for the model,
  `effort.slug` for the effort — never from the display name: deriving it from the name got 79 of
  665 wrong. Since 2026-11-14 the table entries carry no slug, only `id` and `release`; an
  entry is matched by `id` to the archive, or else to its release page (`/models/<release>`,
  which every variant URL now redirects to). The table lists only current releases, so a model
  Copilot sells that the table dropped is read from its archived page (`off_board`) — otherwise
  Gemini 3.8 Flash fell off the board the day the site tidied its table. A non-reasoning mode
  gets no effort and never reaches the board. The stream is their
  implementation detail, not an API — hence `MIN_ROWS`/`MIN_PRICED`. Their free API has no cost or
  time per task, and their `/data/*.txt` chart file is encrypted: leave both alone.
- **A release is timed before it is priced.** GPT-6 Luna and Sol arrived scored and timed but with
  no cost per task. `cost_uusd` stays `None`, the candidate is `priced: false`, and it is shown but
  never planned. Never estimate the price from token counts — the cache-hit share alone moves it 3×.
- **AI Stupid Level published no effort per score** (archived since 2026-11-26). Those runs use each provider's default, so the
  UI says so rather than implying the numbers are comparable to Artificial Analysis's per-effort
  rows. Its
  dashboard score and its per-run history are *different measurements* — they are stored in
  separate series (`aisl-dashboard`, `aisl-run`) and must not be plotted as one line.
- **Deduplication is by content hash.** Polling hourly writes a snapshot only when something moved,
  so the archive is a change log, not 168 copies of Tuesday. `source_run` still records every poll,
  including the failures — that is the honesty log.
- **The AI-credit rate is a quoted fact, not a constant.** GitHub's pricing page says "1 AI credit
  = $0.01 USD"; the collector parses that sentence into snapshot metadata and the whole tier layer
  (`kvasir/budget.py`) divides by it. Never replace it with a literal — if the sentence stops
  parsing, the page must say the rate is assumed. `docs/credits.md` holds the quotes and the
  workload model.
- **Snapshot dedup is on rows, so metadata is refreshed in place.** An unchanged reading writes no
  new snapshot, but `db.archive` updates `meta_json` — otherwise a fact the parser only learned to
  extract today would never reach the database, because the numbers had not moved.
- **The workload model is published with its answer.** Days, tasks per day, role mix, overhead and
  the budget split are constants at the top of `budget.py` and are printed on the page. Re-tuning
  them until the answer looks better is falsifying the answer; replace the model with measured
  usage instead.
- **Availability is derived, not listed.** A model reaches the verdict only if GitHub's Copilot
  pricing page sells it *and* it is not in a disabled family. That first half is data: benchmark-only
  models (Composer, Muse Spark) fall off the board with nobody maintaining anything. Never
  reintroduce a hand-kept "available models" list — the one we had recommended Muse Spark, which
  Copilot does not carry.
- **`KVASIR_DISABLED_MODELS` holds families, not keys.** "fable" covers fable-5 *and* fable-5.1.
  The exact-key list it replaced let fable-5.1 become the recommended architect the day GitHub
  shipped it, because "fable-5" did not match it. Point releases arrive faster than lists get
  updated; match families.
- **Secrets live in the data volume, not only in an environment variable.** `_secret()` reads
  `KVASIR_REFRESH_TOKEN` (the operator token for `POST /api/refresh`), then `refresh_token.key` /
  `secrets.env` under `/data`. The deploy script never writes a secret. The deploy script once
  built its own `docker run`, unlike the Unraid template, so a variable set by one was absent in
  the other: the key installed on 8 September was gone by the 12th, with the file still on disk.
  The volume is the only thing every path keeps. The file must be readable by 99:100 — the
  container is not root.
- **Deploy goes through Unraid, never around it.** `deploy/install-unraid.sh` runs Unraid's
  `update_container` — the same script as the Docker tab's "Apply update" — so the container is
  always built from the template and Unraid records the digest it runs. A `docker pull` + `docker
  run` from the shell leaves that record stale (the tab then offers an update that is already
  running) and lets two recipes for one container drift. Settings belong in
  `unraid/my-Kvasir.xml`, shipped with `--template`.
- **A benchmark can re-baseline under you.** CursorBench 4.0 (2026-09-10) replaced 3.2, dropped the
  top score 19 points and re-ran a third of the models; the Intelligence Index is versioned the
  same way (v4.3 in September 2026), and switching sources on 2026-09-22 changed the unit again. `db.benchmark_versions()` keeps that
  timeline, `/api/history` tags every reading with the version that produced it, and the page says
  so for six weeks after a change. Never compare scores across versions, and never explain a
  shrunken board as a bug before checking the version.
- **Clocks, joined differently.** Output speed is a property of the model and its hardware, so a
  variant that was not timed borrows its family's, labelled with the effort it came from; time per
  task and the wait to the first answer are not, because reasoning effort *is* the time (Opus 5.5:
  1.3 min a task at low, 7.5 at xhigh). The only exception is the labelled lower-bound floor.
  `_speed_block()` keeps them apart on purpose. A zero means absent, never instant.
- **Patience is a ceiling for the loop roles, never a score.** The worker is the role you iterate
  with and the subagent is the loop the architect waits on, so a variant whose time per task (AA's
  decode time per index task, reasoning included — every priced variant has one) passes the
  selected ceiling (`budget.PATIENCE`: Fast 3 min, Balanced 6, Any) cannot hold either; the architect is exempt,
  because a plan is made once and deliberately. It replaced first an 80 tok/s floor, which barred
  whole models once the source timed everything, then the wait to the first answer, which says
  when a loop starts rather than how long it lasts. A ceiling is a promise about time, so under
  one a loop role needs a time: an untimed variant is held to a timed lower effort of the same
  model (`recommend._task_floor`) — without that floor Opus 5.5 · Max, the slowest variant on the
  board, took a Fast worker's seat as "unmeasured" — and with no time at all it takes no loop seat,
  and the card names it. At Any pace it competes. Until 2026-10-14 untimed passed ("absence of
  evidence decides nothing"); then Gemini 4 Argon · High, never timed, took the Fast worker's
  seat at 199 credits a task. Owner's call to reverse it. The loop roles climb a frontier
  *rebuilt* from the quick variants, not the full frontier filtered — a slow rung can hide the
  quick variant it dominated.
- **The map splits each axis in the middle, and each x half has its own scale.** Cost splits at
  $1, time at the worker's patience limit, tokens at the geometric middle; y at the middle of the
  range, as on AA's own charts. A fixed split otherwise lands wherever the data puts it (75% of
  the width for cost, 30% for time) and the attractive quadrant becomes a sliver. Ordering is never
  changed, and the subtitle says the halves are scaled apart. Points estimated from a floor are
  drawn hollow and kept off the Pareto line.
- **A tier is a daily allowance to use up, and the spare is throughput, not quality.** Owner's
  call on 2026-11-19: 200K over 20 working days is 10K a day, and more agent runs are more work
  done. The picks are sized on a *base day* (`TASKS_PER_DAY` in `ROLE_MIX`, split by
  `BUDGET_SHARES`) — the smallest day worth planning for, not a forecast. What the day's allowance
  buys past it is reported per role as `extra_per_day` (more worker tasks, subagent runs, or
  plans). This replaced a surplus walk that bought dearer models up to 80–90% of the tier: under a
  patience ceiling money cannot buy a better loop model, only more of them, and the walk left
  Power at 7% used. The worker may not score more *or cost more per task* than the architect.
  One model at several efforts is allowed — effort is the dial between the roles.
- **The subagent is chosen on the agentic evaluations, not the Intelligence Index.** It is what
  the architect delegates to and does not watch. `agentic_score` is the mean of AutomationBench-AA
  (`automation_bench`, multi-step work across tools and APIs) and Terminal-Bench 4.1. Within the
  worker's patience it starts at the cheapest variant at `SUBAGENT_BAR` (75%) of the agentic
  leader and climbs while an agentic point costs at most `FAIR_USD_PER_PP` — the worker's
  discipline on a different axis. A share of the leader, never a fixed score; set with the role,
  not tuned. It never costs more per task than the architect and is never its exact variant —
  at Any pace the ladder once climbed onto Carbon · High, the architect itself, at 36 minutes a
  task. Nothing over the bar within patience → the best that is, flagged `under_bar`. A
  variant without both scores cannot take the seat; a board without them says so. Both run in
  AA's own harness, and cost and time per task are still the Intelligence Index runs' — the
  method panel says so.
- **Three roles, not four: there is no scout.** Owner's call on 2026-11-19. The scout (cheapest
  at 75% of the leader, for mechanical work) was the worker's own model at a lower effort in six
  of nine plans on the November board. Its tasks and its share went to the worker; the worker's
  card names a quicker effort of the same model (`budget.quick_option`, at most `QUICK_SHARE` of
  the worker's time) for renames, commit messages and lookups. An effort dial, not a role.
- **Simplify before adding.** The page lost the task table (each row repeated a card's pick —
  the tasks are now a "Use it for" line on the cards) and the gap tracks (one gap left, said on
  the architect's card). Models switched off for us, never scored, or not in Copilot appear in
  the tables only with the full board open. When a section only restates another, remove it.
- **Every deploy a user can see adds a changelog entry — that is the version bump.**
  `kvasir/changelog.py` is the single source: `VERSION` is its newest entry, `/api/changelog`
  serves it, and the page compares it with the last version the browser showed
  (`localStorage["kvasir.seen"]`) to open "What's new" once for a returning visitor. No entry, no
  popup — so write one for anything that changes what the page shows or says, in English, for the
  people who use the page, with `where` pointing at the tab (and map chart) it lives on. Internals
  stay in the commit log. A first visit records the version silently; a visitor from before the
  changelog existed sees the last two weeks.
- **The Coding Agent Index is context, not a score (phase 1, owner 2026-12-01).** A row is
  harness + model + effort; identity is `model_key(release.shortName)` + `effort.slug`, never the
  display name, and a row without one model at one effort is archived but never shown with
  numbers. A page without its index version is refused. Every role card says its pick's run, or
  "Not run as a coding agent at <effort>" with the nearest measured effort of the same model and
  its harness — never an estimate. No pick or plan reads it; the phase 2 options are open in
  `docs/proposals/coding-agent-index.md`. Wall minutes per run are not the patience clock.
- **LiveNerf is a note, not a veto.** One line under Method's "Archived drift": Opus 5.5 through Claude Code on a
  Claude Max subscription, knowledge and reasoning questions, not coding, not Copilot — and the
  line says so. It replaces nothing of AI Stupid Level's role.
- **The answer comes first, the evidence beside it (v2.40).** `answerText` says the plan in one
  sentence, always with an effort for each model. Under it, `lastSwitch` says what changed on the
  newest day with a switch, from the verdict log. It compares each role across that whole day in
  the reader's time zone: on 2026-12-22 the architect moved three hours before the loop roles, and
  reading only the newest record left the architect out. One variant in both loop roles is one
  card with both role names. The reasons fold, the caveats do not. The detail of a point opens
  beside the chart (a sheet on a phone) and never resizes it. Selection is neutral, so cyan,
  violet and sky keep their meaning. On a phone the first screen must hold the answer.
- **Every tab has one layout.** Above a table: what it says and what stands out, side by side over
  the whole width (`.panel-intro`). Under it: short titled notes in columns (`.panel-notes`,
  `notesHtml`). No line of text runs the width of the page. Method is one card per rule, with the
  whole rule in its fold; the numbers a rule turns on stand once, in the strip above the cards.
- **A model's name is the link to its card on Edda.** `modelName` prints it in every table and
  sentence: name in bold, then the effort. On a role card the name opens the Map, so the card link
  stands beside it.
- **An accent as text has its own shade** (`--cyan-text`, `--violet-text`, `--sky-text`,
  `--amber-text`), at least 4.5:1 in both themes. Dots, bars and lines use the accent itself. The
  interaction check measures it. The colour key in Method must say what the page really uses.
- **Excluded models are excluded, never dropped.** Collection and archiving always cover everything
  the sources publish; `/api/view?all=1` opens the board so the cost of the restriction is visible.

## The page: web platform rules

- **Browser support:** use features that are Baseline *widely available* freely. A newer feature
  only with a small fallback of our own (at most ~20 lines), or as a pure enhancement that
  degrades to something that works (`hidden="until-found"`, `closedby`). No polyfills, no
  dependencies — the "no framework" rule covers them.
- **Before touching HTML/CSS/client JS, consult `modern-web-guidance`** (Google Chrome's
  skill, installed under `~/.claude/skills`; `npx -y modern-web-guidance@latest search|retrieve`
  is allowed). It is the reference for patterns; this file wins where they disagree.
- **One-of-several switches are radio groups, not tabs.** Tier, patience and chart pick one
  option and have no panel per option: native radios inside labels styled as buttons
  (`:has(:checked)`). Only the section strip is a real tablist — `role="tabpanel"` sections,
  one tab stop, arrows to move, Enter to open, panels `hidden="until-found"` so find-in-page
  reaches them.

## Behavioural guidelines (Andrej Karpathy skills)

1. **Think before coding** — state assumptions; surface interpretations; ask when a significant
   call is ambiguous rather than guessing.
2. **Simplicity first** — minimum code that solves the problem. No framework on the front end, no
   chart library, no ORM, no scheduler dependency: one asyncio loop, stdlib HTML parsing, inline
   SVG.
3. **Surgical changes** — touch only what the task needs; match existing style.
4. **Goal-driven execution** — "the container is up" is not done. Done is: the public URL answers,
   the four live freshness chips (Artificial Analysis, GitHub Copilot, AA Coding Agents,
   LiveNerf) are green, the AI Stupid Level chip reads *archived*, the verdict names a model
   *with its effort*, and each role card has its "As a coding agent" line.

## Repo commands

```bash
uv venv && uv pip install -e ".[dev]"          # install
.venv/bin/uvicorn kvasir.api:app --port 8688 --reload   # dev server -> http://127.0.0.1:8688
KVASIR_AUTOSTART=0 .venv/bin/uvicorn kvasir.api:app     # dev without touching the network
.venv/bin/pytest -q                            # tests (no network, fixtures in tests/fixtures)
tools/x1-run                                  # test unpushed work and capture screens on X1-255
docker build -t kvasir . && docker run -p 8688:8688 -v $PWD/data:/data kvasir
./deploy/install-unraid.sh --template          # ship it to the box
```

## Architecture in one breath

| File | Responsibility |
|---|---|
| `kvasir/collectors/*.py` | One module per source: `parse()` is pure (tested against saved fixtures), `fetch()` is the network wrapper. |
| `kvasir/htmlparse.py` | Stdlib table + text readers, and `usd_to_uusd()` — the money boundary. |
| `kvasir/naming.py` | Canonical model keys and the effort ladder. The join between the three sources lives here. |
| `kvasir/db.py` | The archive: snapshots, observations, run log, drift series. Content-hash dedup. |
| `kvasir/collect.py` · `scheduler.py` | Poll, archive, log; one loop that asks each source "are you due?" from the database, so a restart never loses the schedule. |
| `kvasir/collectors/aa_agents.py` · `livenerf.py` | Context sources that decide no pick: the Artificial Analysis Coding Agent Index (harness + model + effort per row, identity by rule, version required) and LiveNerf's results table (one drift note for Opus 5.5 through Claude Code). |
| `kvasir/agents.py` | The Coding agents tab (best harness per variant we can start, Copilot CLI rows, harness spread, unidentified rows) and the "As a coding agent" line on each role card — exact run or nearest measured effort, never estimated. |
| `kvasir/recommend.py` | The board: joins the three sources, availability, the value ladder, the gaps between roles, the drift-freshness check, and the archived decision. |
| `kvasir/budget.py` | The roles: one plan per tier × patience — shares, ladder walks, drift veto, patience, subagent, throughput, stop reasons. Every constant is echoed into the API response. |
| `kvasir/catalog.py` | The task list and the three roles — English copy, see the language note above. |
| `kvasir/api.py` | One payload (`/api/view`) for the whole page, plus `/api/history` and `/api/drift` over the archive, and `/api/changelog`. |
| `kvasir/changelog.py` | What changed, release by release, in the page's words — and the app's version. |
| `web/` | The page: `index.html` skeleton, `app.js` rendering, `style.css` in BlinkNeuron colours (cyan = it fits, violet = it is a gap, sky = delegated, the subagent — semantic, never decorative; the cards share row tracks through `subgrid`, so their rows line up). Two faces, dark and light, switched the blinkneuron.eu way (`bn.theme`, `data-theme`, system preference until chosen, applied before first paint). Every colour is a token on `:root` — never a hex literal in `app.js`, where it would stay dark on white; SVG takes tokens through `style=""`, since presentation attributes cannot hold `var()`. |

## Optional product counts

Visitors can use every feature without making a choice. The local usage module reads a
site-specific preference. Only explicit opt-in permits fixed event names. Never add form
values, addresses, identifiers or raw URLs. Keep the release constant in usage.js and the
SWAG allowlist in deploy/ in sync when a measurement cohort changes. Deploy the allowlist
before the client. Keep prior categories while older clients are active. Run the live browser
checks documented in the BlinkNeuron landing repository after deployment.
