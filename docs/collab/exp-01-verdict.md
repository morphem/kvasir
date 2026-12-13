# EXP-01 — Can I start this agent?

Explorer proposal for Controller review · 2026-12-13 · Kvasir v2.22

**Keep the three roles and both scoring rules. Fix the cases where the page promises a run that the user cannot start.** Then explain when one setting serves two roles. The most useful coding comparison fits beside that explanation.

The [Controller report](exp-00-controller-report.md) supplies the December snapshot. I did not query production or use its database. File references below refer to `de92b77`. The branch starts at `fda497e`, which adds only the brief and board. I used saved pages, synthetic inputs, temporary SQLite databases and the local sibling repositories. A reproduction proves a possible failure. It does not establish how often it occurs in production.

## Recommended order

Effort estimates cover implementation and offline checks. They exclude owner decisions and deployment.

| Rank | Change | Daily impact | Effort | Acceptance check |
|---|---|---|---|---|
| 1 | Enforce eligibility before choosing roles | Prevent a disabled or slow recommendation | 1 day | No default picks before both inputs arrive. Every loop pick passes its ceiling, including fallback paths. |
| 2 | Refuse incomplete AA readings and protect the archive | Prevent silent losses and changes to past results | 1–2 days | A broken release or agent row preserves the previous snapshot. History identifies every effort and version. |
| 3 | Explain shared picks and actual spare capacity | Correct misleading text on six of nine December plans | 1 day | All nine plans explain the right effort, workload and constraint. A user can see the first pick on a phone. |
| 4 | Compare coding runs and link the harness | Help users investigate a different coding result | 1–2 days | Exact, comparable runs only. All nine plans stay identical when coding data changes. |
| 5 | Reduce navigation and public API work | Remove stale advice and unnecessary requests | 2 days in small changes | Five panels, old links still work, archive accessible, no public trigger for collection. |

The Controller can review the collector prototype independently of the product decisions. The prototype keeps the same thresholds, sources and roles.

## 1. Which agent can I start? (Q2, Q6)

### Reproductions with the planner

Call `recommend.build` with the default tiers, empty drift rows and a test rate of 0.01 USD per credit. Supply a default Copilot row per key unless stated otherwise. The table uses synthetic variants. Each tuple gives the Intelligence Index, cost in micro-dollars per task and time in seconds. Set both agentic components to the same value as the index for this test.

| Input | Observed on v2.22 | Required behavior |
|---|---|---|
| Heavy Fast. Plan · Max (60, 200000, 600), Loop · Max (55, 250000, 60) | The worker inherits Plan · Max at 10 minutes. The subagent explanation claims that no model has both scores. | Leave both loop seats empty. Explain the architect price limit, the time limit and the exclusion of the architect from delegation. |
| Heavy Fast. Plan · Max (60, 400000, 600), Loop · Max (55, 250000, 182) | Both loop seats take Loop · Max. The page rounds 182 seconds to 3.0 minutes before the check. | Compare seconds with 180. Test 180, 180.1, 360 and 360.1 seconds, including lower bounds. |
| No Copilot rows. Fable 5.2 · Max (60, 400000, 60), default disabled families | Availability is unknown. Both the architect and worker take the disabled model. | Keep the verdict pending. A past successful Copilot snapshot still permits picks with its actual age. |
| Basic Fast. Demo · Max (60, 4000000, 600), Demo · Low (50, 200000, 60) | The reference costs 8,004 credits and fits 13,000. Yet the 35% share excludes Max. Low wins both roles and the card omits the reason. | Distinguish total cost from the share that changed the pick. Compare full variant identities. |
| Basic Fast. Cheap · Max (60, 10490, 60) | The spare buys 558 extra worker tasks according to the plan. Exact arithmetic gives 532. | Calculate capacity from integer costs before rounding credits for display. |

**Where to fix these cases**

- `kvasir/budget.py:396–430,524–531` selects a worker, then can substitute the architect outside the timed pool. Apply the architect bounds to the worker candidates **before** the frontier and climb. Keep the existing patience filter. Share the architect only if it qualifies. Report why the eligible set is empty. Exclude an incomplete base day from throughput claims.
- `kvasir/recommend.py:56–82` rounds the clock that `kvasir/budget.py:110–120` uses. Retain the source seconds and floor effort through the decision. Format minutes at the edge. Keep the owner's floor rule. Carry the lower-bound label into quick options, market points and chart detail too (`budget.py:513–522`, `recommend.py:454–461`, `web/app.js:1356–1371,1446–1479`).
- `kvasir/recommend.py:387–424` marks every candidate available without Copilot. `kvasir/api.py:269–270` sets `ready=false`, but `web/app.js:2273–2277,672–680` overwrites the pending message. Gate plans and the coding leader at the source. Keep source status and an explicitly labelled market preview available. Test an AA-only database through the API and browser. The capture guard already exists at `recommend.py:366–370`.
- `kvasir/budget.py:358–370,481–489,560–577` tests the combined bill and compares only model keys for the missed leader. Compare the reference picks with actual picks by role. Preserve separate total and share tests. `web/app.js:900–910` currently infers a cause from the total alone.
- `kvasir/budget.py:502,542,549–556` divides by a price rounded to one decimal. The last example costs 1.049 credits per task. The exact count is `floor((650 - 6 × 1.049 × 1.15) / (1.049 × 1.15))`. Use the parsed rate in micro-dollars and rational workload factors. Keep all workload constants unchanged.

These examples do not establish that an invalid fallback caused the December sweep. The nine published plans alone cannot reconstruct the frontiers.

### What the sweep actually tells us

I count **25 of 27 seats for GPT-6.3 Astra**, **seven distinct winning variants** and **six identical worker/subagent pairs** in the [December table](exp-00-controller-report.md#live-verdict-board-snapshot-2026-12-13). Heavy and Power have identical picks at each pace. Their allowances are 5,000 and 10,000 credits per working day. A common winner on two frontiers is plausible. Both draw from the same priced pool, share a time limit and use overlapping evaluations (`docs/sources.md:11–17`, `budget.py:216–234,313–355`). Do not force a second family or tune the 75% bar.

**Reproduced in Node.** I ran the worker note block at `web/app.js:619–630` with the Heavy Fast identities. It says “Same model as the architect and the subagent, at a different effort.” The worker and subagent both use Medium. Only the architect uses Max. The server only sets `same_as` for worker and architect (`budget.py:509–512`).

Reuse `rolesPickingNow` and `candidateId` (`web/app.js:167,1394–1401`). Separate exact peers from other efforts. Keep three cards and the coding line on each. Replace the worker aside with one sentence.

> Use GPT-6.3 Astra · Medium for both loops. It wins on intelligence for interactive work and on agentic performance for delegation.

When each role has the same key and effort across tiers, put the change in spare capacity beside the tier switch. Show one example per role with “or” between alternatives. Say “extra index tasks” for the subagent. The planner never divides by the Coding Agent Index cost per run. Test same family with distinct efforts, exact peers, different families and empty seats.

## 2. Can we trust the next reading? (Q6)

### Prototype on `exp/exp-01-verdict` · commit `1a19cc2`

The December 1 fixture has 68 rows. Replacing the first with an unresolved reference still returned 67 rows and 60 named, priced and timed rows. Removing every index score still returned 68 rows and 61 counted toward the minimum. No score could reach the table. Mixing one FrontierCode v3.0 component with v2.0 also passed. The parser removed the version suffix before comparison (`kvasir/collectors/aa_agents.py:75–76,182–225`).

The prototype rejects an unresolved row or missing ID before deduplication. It requires a harness on identified runs and a score for the named minimum. It compares original dataset names across rows and still checks three distinct normalized keys. It retains primary-table precedence, unknown-model archival, the version guard and both minimum counts. The original fixture produces identical rows and metadata.

Five new tests in `tests/test_collectors.py` fail against the original parser and pass with the prototype. One uses the split comparison fixture. In a separate mock HTTP trial, a good page, a broken reference and the same good page produced three runs, one failure and one snapshot. The failure flag cleared on recovery.

**Residual risk.** A stricter read may reject a new valid upstream format. The split fixture also passes with one entire comparison group absent (59 rows, 50 named, down from 72 and 62). No dangling reference remains in that case. Record per-table counts, distinct IDs, resolved references, harness coverage and component IDs. Compare with upstream totals when available. Flag abrupt losses for review. Avoid fixed model lists or an assumption that the table can never shrink.

### Main leaderboard and failure recovery

**Reproduced with mock HTTP.** Start with `aa_known` from `tests/test_collectors.py:31` and one more archived, sold key absent from the board. Give its release URL an HTTP 200 response with empty HTML. `artificialanalysis.fetch` accepted all 697 fixture entries and silently lost the extra key. The next `off_board(rows, sold, rows)` returned no URL for it.

`kvasir/collectors/artificialanalysis.py:271–292,426–448` treats zero matching records like a retirement. Require a matching key after a successful response. Retain the explicit 404 retirement path. Test empty HTML, wrong release, valid release and 404. Also check unique IDs and priced coverage after folding. The existing guards count entries before folding (`232–260,344–368`).

**Code trace.** The same collector takes the maximum version across documents or inherits the old version (`378–383,404–414,433–448`). An off-board page can relabel the full board. `tests/test_collectors.py:309–372` explicitly expects this. Distinguish historical text from current version evidence. Require consistent current versions before combining reads. Refuse an ambiguous transition and retain the prior data. Test a warm archive with no fresh version evidence.

The [reported](exp-00-controller-report.md) 133/651 and 5/23 failures are lifetime counts. They do not identify a cause or a current rate. `db.py:377–415` counts all attempts. `scheduler.py:43–54` uses the last attempt, including failures. A transient failure can therefore wait a full interval.

- Record the stage, HTTP status class and sanitized reason in the local run log. Measure the last 7 and 30 days, consecutive failures and age since success.
- Permit one delayed retry for transient transport errors under the existing lock. Respect service retry instructions. Log both attempts. Do not retry parser failures on a tight loop.
- Keep small fixtures for each layout. Test missing components, unresolved references, release mismatches and recovery. Preserve every existing minimum.

## 3. What does the coding evidence change? (Q1, Q2)

**Recommend D as context.** The [Phase 2 proposal](../proposals/coding-agent-index.md#3-recommendation-logic) predates the new split. The Controller reports exact effort matches for all 27 seats. Those are seven distinct variants. The Coding Agent Index covers 22 of 59 variants overall. Neither of the two Copilot CLI rows matches any winner. FrontierCode-AA 2.0 covers all 59, including one unpriced variant.

| Option | Decision | Reason and test |
|---|---|---|
| A · Replace the subagent score on complete plans | Park | Count every eligible priced variant for each pace and version. Require a common harness too. Overall coverage cannot tell us whether Fast has complete coverage. Never fill gaps from another scale. |
| B · Use wall minutes for delegation | Park | A whole agent run includes work outside the index task clock. A separate run limit needs explicit owner approval, coverage and a workload measured in runs. |
| C · Warn about a cheaper, stronger coding agent | Narrow | Compare exact efforts on the same harness and index version. Require known run costs, lower cost and higher score. Apply normal eligibility and patience to index tasks separately. Never issue a Copilot warning from a different harness. |
| D · Show a coding alternative on demand | Prefer | Compare the AA model-level FrontierCode result among eligible variants. Keep the current role selection. Show a separate harness comparison only where the measurement exists. |

For D, start with the worker's eligible set before the Intelligence frontier. Require an enabled, sold and priced variant within the worker share and architect bounds. Apply patience on the index task clock. Use only a measured time for a claim that a variant is faster. Show one alternative with a higher **model-level** FrontierCode score and no higher task cost. Resolve ties by lower cost, then stable key and effort. Show both efforts, scores, task costs and times. Suppress the comparison when either score or its version is missing. Do not mix in the agent table's FrontierCode component. This diagnostic can live in All models under the selected worker.

For coding runs, the [December example](exp-00-controller-report.md) illustrates why the distinction matters.

| Coding Agent Index v2.1 | Harness | Index | Credits per run | Wall minutes per run | Fallback |
|---|---|---:|---:|---:|---:|
| GPT-6.3 Astra · Max | Codex | 55.3 | 619.7 | 22.7 | 0% |
| Gemini 4 Neon · Extra High | Antigravity CLI | 58.6 | 686.0 | 30.5 | 0% |
| Opus 5.5 · Max | Claude Code | 58.2 | 1,261.3 | 65.3 | 8% |

Neon gains 3.3 points at 66.3 more credits and 7.8 more wall minutes per run. It fails C on cost and harness. The table cannot establish a better Copilot choice. Do not call it the planner's runner-up. Replace “Best coding agent we can start” with “Highest measured run for an enabled model” (`web/app.js:2007–2016`). Show the harness and fallback next to the comparison. Preserve nearest-effort text for context only.

Two more code traces matter before Phase 2. `kvasir/agents.py:65–69` treats an unknown cost as zero on a score tie. Prefer a known price. `agents.py:154–190` retains only the best harness plus Copilot by default. Compare common harnesses **before** that reduction. Reuse the availability rules from `recommend.py:96–101,223–247`. The current agent view takes all Copilot price tiers at `api.py:242`.

## 4. What should the first screen contain? (Q3, Q4)

The X1 fixture screen at 390 × 844 shows five stacked freshness chips. The first card starts near the bottom. Its model name is below the viewport. The light Coding agents screen also spends most of its height on the introduction. These are fixture observations, not measurements of the December site.

**First change.** Put the selected model and effort for each role immediately below the two radio groups. Use the existing verdict area. Collapse healthy source details into one disclosure below it. Always expose failures, stale inputs, an assumed credit rate and the archived status. Keep all source links and ages available. Test both themes at 390 px with one failing input and with all inputs healthy.

**Preferred navigation** keeps Map, Budget, Coding agents, All models and Method. A smaller alternative moves only Drift, leaving six panels. Avoid an eighth History tab.

- Keep Budget for its unique daily alternatives and workload assumptions (`web/app.js:894–946`). Remove repeated descriptions from Method. Move Value ladder into a disclosure under the cost map. Its marginal price per point earns a place. Its full variant mode repeats All models (`web/index.html:118–151`).
- Keep tier, patience and chart as native radio groups. Keep the global availability switch and amber caveat. Keep market dots local to Map. Remove the ladder's separate expansion switch. Preserve keyboard navigation, find-in-page, saved panel IDs, changelog destinations and old `#value` and `#drift` links (`web/app.js:83–157`, `web/style.css:595–641`).
- Move the dated AI Stupid Level table to Method under “Archived drift”. Keep the archived chip, provider-default effort caveat and separate dashboard and run series. Keep the LiveNerf note separate with its window date, subscription, harness and limits. Remove Drift from All models, card properties, map detail and the page description (`web/index.html:7,190–213,241`, `web/app.js:837–849,1451,1897–1918`).
- On a fresh database, `api.py:118–121` omits the archive chip. `web/app.js:2128–2135` then describes an active veto despite `drift_live=false`. Render policy from the flag. Render archive availability from the snapshot. Test both states.
- Retain the retired registry, parser fixtures, read APIs and veto-off tests. Retire network wrappers, credential loading, obsolete template guidance and scheduler branches together (`config.py:79–94,121–129`, `collect.py:65–137`, `scheduler.py:32–40,67–77`, `unraid/my-Kvasir.xml:43`). Preserve the historical interval field until clients migrate (`tests/test_api.py:177–189`). Leave stored keys and archived data untouched.

**No replacement recommended.** I checked two public alternatives. [Decision Drift publishes attributed daily data](https://decisiondrift.dev/data/). Its [method](https://decisiondrift.dev/method/) measures changes in probability answers to decision questions. [Litmiq](https://litmiq.com/model-drift) publishes CC BY 4.0 results for six open models hosted on Cloudflare. Its task set excludes coding. Neither establishes cross-model coding drift at known efforts in the target harness. Keep any new source and any veto as separate owner decisions.

### A useful history view needs provenance first

**Reproduced.** Archive two efforts of Demo, first at v5.0.1 and then with identical rows at v5.0.2. The second call returns the first snapshot ID and `changed=False`. Both older points now say v5.0.2. An unfiltered history query returns neither effort (`kvasir/db.py:115–131,237–264`, `api.py:299–315`).

- Create a snapshot when a known benchmark version changes. Preserve in-place metadata enrichment for previously missing facts. Test version changes separately from the Copilot metadata refresh. Return `o.effort` on every point. Keep series separate by source, version, model, effort and harness.
- `recommend.py:327–372` records picks, prices, scores, rate and thresholds. It omits benchmark version, workload, role shares and decision inputs such as the subagent score. A cost change can produce a new record without a switch. Add version and rule provenance prospectively. Never infer missing historic reasons.
- Start with a disclosure under Budget showing the last actual role change for the selected tier and patience. Fetch `/api/recommendations` on demand for a short window. Compare key and effort per role, including vacancies. Say when the window has no change. Hide it on the full board because capture records only the default scope. Keep `/api/history` for later model detail. Never draw a line across a version change.

### Frontend and API maintenance (Q4, Q6)

1. Extract pure formatting and identity helpers, then Coding agents and the map as native ES modules. Keep one state owner and pass data and callbacks explicitly. `renderAll` currently rebuilds every section (`web/app.js:2188–2211`). Preserve searchable hidden content. Avoid a framework, build step or a rewrite. Check every module response and both themes. Reuse the server's revalidation policy (`api.py:341–348`) after testing a warm upgrade. Remove manual version queries at `web/index.html:14,289` only after that test.
2. Keep public reads independent of collection. Remove public manual refresh if no operator depends on it. Otherwise restrict it to an authenticated operator route. Enforce the collection policy even with autostart off. The process cooldown and lock control scheduling (`api.py:318–338`, `collect.py:131–139`). Verify that ordinary reads make no upstream requests. I did not test the production edge.
3. Allow only public metadata in `_sources_block` (`api.py:94–115`). Keep `folded` in SQLite. Replace raw errors with short public categories and retain diagnostics locally. Reuse the loaded snapshot metadata for the chips. Independent reads can otherwise mix generations. `_drift_block` opens a series query per archived model (`api.py:144–172`). Fetch the archive on demand or batch those reads. Measure response bytes and query counts before changing the repeated pick objects. Preserve existing API consumers.
4. The reviewed HTML and SVG paths escape labels and harness names (`web/app.js:318–331,1290–1302,2052–2059`). Prefer text nodes for new strings. Enforce the expected HTTPS origin and path before creating links. Add inert text and URL validation tests. This was a defensive code review, without live security testing.
5. Update `docs/sources.md:67–80,104–125` for FrontierCode fields, split comparison rows, ID precedence and the harness fallback. Document `/api/recommendations` beside `README.md:100–103`. Track the two test warnings separately. Set an explicit asyncio fixture scope and check TestClient compatibility during dependency maintenance.

## 5. Where should a reader go next? (Q5)

**Bifrost.** Add one “Compare with Copilot CLI” link to the Coding agents detail. Bifrost already accepts [a Copilot CLI and Codex comparison](https://bifrost.blinkneuron.eu/harnesses/#mode=org&cmp=copilot-cli%2Ccodex-cli). Its fragment decoder accepts two to four distinct IDs. The page filters unknown IDs and restores defaults if fewer than two survive.

I checked Bifrost `c7ec103`, `src/core/harnessFilter.ts:506–579`, `src/harnessesPage.ts:39–55,83–99` and `src/data/harness-compare.json:3,365,537,703`. AA uses `codex` where Bifrost uses `codex-cli`. Use a small tested mapping for supported pairs only. For an unknown harness or Copilot itself, link to [the comparator](https://bifrost.blinkneuron.eu/harnesses/) without a fragment. A fragment selects a shared profile. Label the organization mode. Keep policy, authentication details and provider data in Bifrost.

**Edda.** Edda `4e26ba4` already generates [the public map](https://edda.blinkneuron.eu/kvasir-map.json) from `kvasirKey` in `scripts/generate-model-pages.mjs:125–165`. It omits the vendor ID and regenerates the date on each build. Request the vendor ID from Edda. Retain the current fallback for older exports (`kvasir/edda.py:9–28`). Check changes in `models` independently of the generation date.

| Option | Benefit | Cost |
|---|---|---|
| Validate and refresh the bundle during release preparation | Preferred first step. No runtime dependency. One reviewed diff with the release. | Card updates wait for a Kvasir release. |
| Periodic server fetch into SQLite with bundled fallback | Removes routine map commits. Supports independent releases. | Requires a last-good cache, validation, age reporting and failure tests. |
| Browser fetch on each visit | Independent updates | Adds a cross-site dependency to every visit. Reject for this page. |

Use the checks in `tests/test_edda_bridge.py:15–31`. Reject duplicates, invalid origins, key mismatches, missing fields and unexplained losses. Compare against a saved fixture offline. Keep the last good export on failure. Missing Terra remains a question for Edda. Never construct a guessed card URL.

**The return link needs attention first.** Edda sends `?model=<key>#map` or `#models` (`src/modelPage.ts:198–203`). In `web/app.js:2232–2248` any absent key enables the full board, even if the second request finds nothing. `recommend.py:401–424` then recomputes all nine plans with unavailable models. Keep the default verdict on entry. Offer an explicit comparison when the key is excluded. Explain an unknown key without changing scope. Test enabled, disabled, unpriced and missing keys.

**Audience.** Keep Copilot first. The page uses `?all=1` on the **API**. The browser switch controls that request (`web/app.js:27,2214–2223`). Label full-board results as hypothetical. Use the existing AA dollars per task in chart detail. A personal plan would require its own workload, availability and billing rules. Defer that decision.

## Verification and handoff

- `tools/x1-run` run `20261213-023757-1d4ff6` passed. Its `.venv/bin/pytest -q` suite passed 140 tests. The brand parity test skipped because the isolated runner has no adjacent xreal checkout.
- `.venv/bin/pytest -q tests/test_siblings.py` passed both tests locally, including brand parity. The asyncio scope and Starlette TestClient warnings remain.
- Playwright captured 32 screens across seven panels and the page header, in two themes at two widths. I inspected the phone header and Coding agents samples. The smoke archive uses the September board and the December 1 agent fixture. It does not reproduce the December 13 sweep.
- No production access, deployment, external push or change to `main`. No new page copy or changelog entry. The prototype only changes the agent reader and its tests.

**Controller review.** Review `1a19cc2` separately. Replay the split layout with a recent approved fixture before integration. Prioritize the planner and off-board regressions. Confirm navigation and coding context with the owner before changing the page. Add a changelog entry for each visible release.
