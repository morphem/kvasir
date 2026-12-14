# EXP-02 — Which agent can I start on my subscriptions?

Explorer proposal · 2026-12-13 · [Brief](exp-02-brief.md) · Kvasir v2.23 at `f58c103`

**Keep Organisation Copilot as the landing view.** Add a Personal view for paid ChatGPT Plus, Claude Pro and Google AI Pro. Use public evidence of included access. Choose roles on the existing AA frontiers without a monthly spending target. Give the reader a way to exclude a plan for this session.

First verify the access evidence. Split the client in small steps before adding the second view. Ship a comparison of two efforts after the units and access states are stable. This document proposes changes. It makes no production changes.

## 1. What the three plans establish

“3 × $20” names the intended audience. Prices, promotions and regional taxes vary. Never convert the fees into a shared $60 allowance. Keep the three plan names visible under Personal.

| Plan and native client | Public evidence checked on 2026-12-13 | Consequence |
|---|---|---|
| ChatGPT Plus · Codex CLI | [Codex pricing](https://developers.openai.com/codex/pricing/) lists GPT-6.3 Astra under Plus. [Model selection](https://learn.chatgpt.com/docs/models) describes the CLI picker and effort controls. | Show Astra with its measured efforts. The pricing table estimates messages and cannot predict tasks left. Check the exact CLI effort separately. |
| Claude Pro · Claude Code | [Pro includes Claude Code](https://support.claude.com/en/articles/8325606-what-is-the-pro-plan). [Fable on Pro](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan) requires separate usage credits. [Model configuration](https://code.claude.com/docs/en/model-config) describes aliases and effort settings. | A visible picker entry can cost extra from the first request. Exclude Fable from included picks. Resolve aliases to a specific release before joining. |
| Paid Google AI Pro · Antigravity CLI | [The model table and effort guide](https://antigravity.google/docs/models/) distinguish paid Pro from trials. Gemini 4 Neon supports Extra, mapped to CLI `xhigh`. | Accept a supported paid route and effort. Exclude trial assumptions and automatic model routing. Keep separate limits visible where documented. |

Two important corrections to the brief follow from the evidence.

- `kvasir/naming.py:53–59` classifies Fable as Anthropic. A three-vendor filter admits it. The exclusion follows from Pro billing.
- A model maker and a subscription provider can differ. Google also lists Claude models. Charge attribution follows the selected route. Never infer a Claude Pro entitlement from a Google listing. For the first release, restrict picks to each maker's native route. Display other documented routes as context until their effort and billing rules are verified.

## 2. Availability options

| Design | New releases | Failure mode | Recommendation |
|---|---|---|---|
| Vendor, AA lifecycle and Edda cards with exclusions | Appears immediately | Includes API-only releases and paid extras. Missing cards hide releases. | Use only for discovery. |
| Three independent readers of public plan and client documentation | Appears after a valid reading | Layout changes and incomplete documentation leave gaps. | **Prefer this.** Show the evidence and unknowns. |
| Reviewed extracts of the same official tables, updated with releases | Appears after review | Lags fast releases and requires maintenance. | Fallback for documents that cannot be read reliably. Expire the evidence. |

### Contract for the preferred option

Use one source per plan. Each pure parser consumes saved public documents for that plan. Start with the Plus model table, Claude Code plan and model sections, and Antigravity's plan matrix. Check permitted access before scheduling a reader. Do not query account pickers, credentials, private endpoints or usage histories. A reviewed extract must retain the source section, capture date and content hash. Never add a manually approved list of model keys.

Store facts as observations in the existing archive. Each fact carries plan, client, canonical release key, effort if specified, inclusion status, conditions, source URL, section, and observation time. Use `model_key` for names and the existing effort ladder. An unspecified effort is evidence about the model only. It never grants every effort. Join plan and client facts on the same release and route. Require an explicit mapping for different effort labels. Persistent, Auto and multi-model modes have no fixed AA effort.

1. Read the complete plan section. Verify plan headers, expected sections, nonempty identities and source-specific row minima from reviewed fixtures. Validate references and reject conflicting facts for the same scope. A specific extra-charge exception overrides a general plan statement. Refuse ambiguous reads atomically. Keep every existing AA guard.
2. On failure, retain the last complete snapshot, date and amber error. Use the last verified facts for at most 48 hours after a successful check. This proposed grace period assumes daily checks. Measure it from successful runs, since unchanged snapshots keep their old capture date. After expiry mark that plan unknown and exclude it from picks. Label partial coverage explicitly. Never infer removal from a failed read.
3. Build from the complete AA snapshot before Copilot filtering (`recommend.py:417–475`). Keep Copilot disabled families local to Organisation. A current, named, scored variant needs positive included-plan evidence and a matching selectable effort. Require a known AA task cost for any role. Preserve unpriced variants with an explanation. Exclude deprecated, legacy-only, open-weight-only, API-only and higher-tier-only routes. Keep unsupported vendors outside Personal.
4. Distinguish **Included**, **Check effort**, **Extra charge**, **Unavailable** and **Unknown**. Display the reason and source date. Keep plan-confirmed models with unresolved efforts visible under “Check effort”. Never give these rows a role. A missing Edda card has no effect. If no eligible route remains, show empty roles and the missing evidence.
5. The AA off-board recovery path currently follows Copilot sales (`collectors/artificialanalysis.py`, `off_board`). Include previously archived releases with confirmed Personal access in the recovery inputs. Preserve the existing 404 and version checks. Never invent a URL for a release absent from both AA and the archive.

**Astra acceptance case.** A new Plus row for GPT-6.3 Astra creates `gpt-6.3-astra` without a code edit. Show the AA price from that exact effort. For example, the [December 13 snapshot](exp-00-controller-report.md) gives GPT-6.3 Astra · Max at $6.13 per Intelligence Index task. This is a dated example. The [API model page](https://developers.openai.com/api/docs/models/gpt-6.3-astra) alone cannot establish Plus CLI access to Max. Keep the effort conditional until the client evidence resolves it. The organisation exclusion remains in force.

**Release gate.** Produce a coverage table per plan from reviewed fixtures before enabling recommendations. Count plan-confirmed models, matched AA efforts, selectable efforts, priced efforts and eligible loop variants separately. If public sources cannot establish exact efforts, ship the evidence view first. Never promise that a specific account has quota remaining.

## 3. How to choose the roles

| Option | Selection | Trade-off |
|---|---|---|
| A · Highest score within patience | Maximize each role's score under its existing bounds. | Simple. A tiny improvement can require a much more expensive AA run. |
| B · Spread roles across subscriptions | Prefer a different plan for each role. | Can reduce concentration. It sacrifices quality without observing any remaining balance. |
| C · Existing value rules without tier shares | Let AA task cost limit marginal upgrades. Let the reader pause a plan. | **Recommended.** Familiar choices, no fabricated quota weights. A single plan can still win every role. |

Use `cost_uusd` for comparisons. Show **AA $ / index task** and **AA $ / agent run** separately. Both are benchmark costs. Neither predicts the actual bill, remaining messages or relative quota consumption across providers. Hide all credit conversions, daily spare, reference bill and monthly projections in Personal. Keep the GitHub quote and rate logic unchanged for Organisation.

- Architect takes the highest Intelligence Index among eligible priced variants. Break ties by lower task cost, then canonical key and effort. No patience limit applies.
- Worker uses `_below`, `_loop_pool` and `_climb` in `kvasir/budget.py:181–193,300–313,594–604`. Apply the architect bounds before rebuilding the frontier. Keep the $0.75 per point rule. Omit the share test.
- Subagent uses `subagent_bar` and `_subagent` on the eligible pool. Keep both agentic components, 75% of the leader, the fair step, price cap, distinct architect variant and under-bar explanation. A role describes a task to delegate. No automatic transfer between clients is implied.
- Preserve Fast, Balanced and Any, raw seconds and labelled floors. Apply the same eligibility to quick efforts and coding alternatives. Keep both coding benchmarks as context. Never substitute a nearest effort into a decision.
- When a user pauses a plan, remove its routes before computing the leader, bounds and frontiers. Recompute all roles. Never rotate accounts or trigger a client. If a reader has no quota information, show “Remaining usage unknown”.

**Offline experiment.** I called the v2.23 planner helpers with these synthetic rows. Both agentic inputs equal the agentic column. A, B and C denote separate plans.

| Variant | Intelligence | Agentic | Cost in micro-dollars | Seconds |
|---|---:|---:|---:|---:|
| A · Max | 65 | 80 | 6000000 | 680 |
| A · Medium | 60 | 70 | 1400000 | 181 |
| B · High | 57 | 63 | 400000 | 160 |
| C · Low | 52 | 68 | 300000 | 115 |

Fast chose A · Max, B · High and C · Low in role order. Balanced and Any chose A · Max and A · Medium for both loops. The 181-second variant misses Fast by one second. A forced provider split would change the Balanced answer without evidence that A is exhausted.

## 4. One explicit audience switch

Use native radios labelled **Organisation Copilot** and **Personal** above patience. Replace the tier row in Personal with one line naming the plans. Keep the five panel IDs. Change Budget's visible name to **Subscriptions** in Personal. Use it for plan evidence, check times, exclusions and session-only “Pause” controls. Never display the organisation verdict log there.

| Entry | Scope and behavior |
|---|---|
| `/` | Organisation, existing tier preference and nine plans. No saved audience override. |
| `/?lens=personal&patience=fast#budget` | Personal, Fast, Subscriptions. Accept only known enum values. |
| `/?lens=personal&all=1#models` | Personal with an amber market comparison. Excluded rows stay out of role selection. |
| `/?all=1` | Explicit Organisation hypothetical. Preserve v2.23 API behavior and the amber warning above every hypothetical answer. |
| `/?model=gpt-6.3-astra#map` | Remain in Organisation. Explain the exclusion. Offer a deliberate Personal link when evidence exists. |

The full-board switch is separate from the audience radios. In Personal label it “Show excluded models for comparison”. Preserve the existing Organisation label. Clear full-board mode on an audience change. Keep market dots chart-only. Show a persistent text badge on the verdict with the audience and any hypothetical state. Exclude paused plans from share URLs. Indicate that shared links restore all three plans.

Keep `GET /api/view` unchanged by default. Add `lens=personal` and a validated optional list of paused plan IDs. Return plan states, evidence and `plans_by_patience` with no tier keys. Reject unsupported API combinations. Do not serialize balances or credentials. Capture only organisation decisions. Reuse AA observations and pure planner helpers. Do not call `plan_for_tier` with an infinite budget. Adapt `agents.py:53–84,127–139,172+` to accept route eligibility and omit credit output. Keep exact harness labels even when a benchmark used a different client.

**Sibling links.** Bifrost at `026d96d` distinguishes policy IDs in `src/data/policies.json` from filter IDs in `src/data/harness-compare.json`. Its Individual preset also selects Copilot (`src/core/harnessFilter.ts:223–230,539–583`). Use [this three-plan comparator](https://bifrost.blinkneuron.eu/harnesses/#mode=ind&providers=chatgpt-plan%2Cclaude-plan%2Cgoogle-ai-plan&sanctioned=1&cmp=codex-cli%2Cclaude-code%2Cantigravity-cli). Keep the existing origin and path checks in `web/app.js:2377–2408`. Leave route policy to Bifrost. Keep Edda's bundled exact-key links for lifecycle and card evidence. Neither sibling decides entitlement.

## 5. Native modules without a build step

Keep `web/app.js` as the only entry. Change the final script at `web/index.html:294` to `<script type="module" src="/app.js?v=2.23"></script>` with the release version at integration. Leave the classic inline `bn.theme` script at line 12 before first paint. Use explicit relative imports with file extensions. Keep the existing CSS tokens, subgrid and phone rules (`web/style.css:151–174,905–945`). No toolchain or dependency change is necessary. The Dockerfile already copies the whole web directory.

| File under `web/` | Owns | Current anchors in `app.js` |
|---|---|---|
| `app.js` | Bootstrap, single mutable state, action handlers, refresh timer, request sequence and render order | 30–44, 2516–2698, final boot |
| `js/navigation.js` | Panel definitions, legacy destinations, keyboard behavior, radio groups and URL parsing | 17–29, 91–181, 440–508 |
| `js/view.js` | Pure plan selection, candidate identity, exact peers, family and role selectors | 183–247, 751–815, 1653–1661 |
| `js/format.js` | Pure numbers, units, timing and floor text with explicit ceilings | 289–335, 1195–1231 |
| `js/dom.js` | Escaping, element creation, counters, table sorting and focus helpers | 336–346, 572–598, 1821–1884 |
| `js/links.js` | Edda and Bifrost validation and link creation | 347–363, 2377–2408 |
| `js/verdict.js` | Cards, clocks, shared notes, agent lines and provenance | 509–991 |
| `js/budget.js` | Budget, last change and Personal subscriptions | 992–1194 |
| `js/map.js` | SVG, axes, family picker, tooltip, ladder and selected detail | 258–288, 1232–1820 and scatter events |
| `js/models.js` | All models, time filter, coding alternative and comparison | 2053–2242 |
| `js/agents.js` | Coding agent table and harness evidence | 2243–2376 |
| `js/sources.js` | Freshness, Method, archived drift and LiveNerf | 364–439, 1904–2052, 2411–2515 |
| `js/shell.js` | Theme control, changelog dialog and storage helpers | 59–80, 2701 onward |

**Boundaries.** Entry imports panels. Panels import shared helpers. No panel imports the entry or another panel. Pass a read-only render snapshot and named callbacks to each panel. Use a single delegated listener per stable root. Keep tooltip geometry and focus local. Move `view._scales` into derived render data. Keep selection as key plus effort. Constrain history requests to the current scope.

At each switch, increment the existing `viewRequest` counter before fetching. Validate status, audience and response generation before rendering. Commit switch, labels and data together. On failure retain the previous labelled view and restore its controls. An old response must never relabel organisation picks as Personal. Use URL parameters for audience, tier, patience and explicit comparison. Keep panel hashes and legacy redirects. Restore on browser navigation without triggering another history entry. Render all five panels to preserve find-in-page and `beforematch`.

### Migration and verification

1. Move pure functions first. Pass ceilings into time formatting. Replace `tests/test_page.py:64–66,106–111,125–140` source slicing and fake globals with imports of real exports in Node. Use a scoped `web/js/package.json` containing only `{"type":"module"}` if the test runtime needs explicit ESM mode. No packages or build scripts.
2. Move navigation and shell. Point `tests/test_api.py:437–448` directly at the panel registry. Check old `#drift` and `#value` destinations, saved tabs, dialog links, arrow keys and Enter. Test in-page search and the fallback hidden state.
3. Move one panel per review. Replace single-file absence checks in `tests/test_page.py:19–61` with behavior checks or checks across all shipped modules. Keep URL validation tests on the owning module. Verify model links never change scope implicitly.
4. Keep both existing version queries for CSS and entry JS. Imports do not inherit the query. Extend `tests/test_api.py:280–284` to request every module and check status 200, JavaScript MIME type and `Cache-Control: no-cache`. Test a warm reload after a leaf-only change. Fail on missing imports and browser errors.
5. Freeze organisation outputs for all nine plans before introducing Personal. Replay missing Copilot, absent plan, partial parser, unpriced model, 180/181 seconds, identical peers and rapid audience switches. Verify zero organisation credit fields in Personal cards, tooltips, tables, history and Method.
6. Run `tools/x1-run` with offline fixtures. Extend `tools/check_screens.py` for both audiences, both themes, 390 × 844 and desktop. Check first model visibility, tab order, focus after refresh, reduced motion and stale badges. Add the user-facing changelog entry at release.

## 6. Interactions ranked by daily value

1. **Compare two variants · high value, medium effort.** Reuse the selected map detail. Add “Pin for comparison” there and in All models. A second selection opens one inline two-column comparison. Put the effort beside each model. Show Intelligence, agentic score, FrontierCode, cost per index task, decode minutes, first answer and Edda links. Put coding runs in a separate row with harness, version and fallback. Calculate a run delta only for exact efforts on the same harness and version. Suppress deltas for missing values, floors or different units. On phones, use two narrow value columns with a common heading per metric. Provide “Clear comparison”, keyboard focus return and an announcement if a refresh removes a variant. Never silently replace a pinned effort.
2. **Jump from a card to its point · high value, small effort.** Make the existing model name a button. Open Map, select the exact variant, focus its detail and preserve the chosen axis. If that axis lacks a value, explain why and offer Cost. Use the same selection from the ladder and table. Avoid extra chips above the first card. This is the first interaction to implement because it supplies the comparison's selection path.
3. **Score history · defer.** Budget already reports the last role change. A timeline earns its place only if users need to explain repeated switches. Then fetch history on demand for the pinned key, effort and harness. Separate series by source and version. Break SVG lines at unknown versions, data gaps and re-baselines. Never attach the organisation log to Personal.

Cut a sixth tab, quota gauges, automatic provider rotation, a second full-board toggle, blended coding scores and decorative animations. Keep the existing reduced-motion and forced-colour paths.

## Handoff

The first review decisions are the native-route scope, the proposed evidence expiry and option C. The main unknown is the number of exact efforts that public plan documentation can substantiate. Validate that coverage before promising three filled roles.

I verified the planner example, model normalization, Bifrost IDs, URL decoder and test dependencies against the local sources. The public documentation review establishes examples, not exhaustive coverage. This branch contains design documents only. No application, deployment, production archive or sibling repository changed. The implementation checks above remain future gates.
