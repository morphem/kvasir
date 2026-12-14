# EXP-03 | Model links, collection failures and archive detail

Explorer proposal · 2026-12-14 · Kvasir v2.24 (`324e2eb`)

Start with failure reporting and the retry. Remove retired polling in a separate change. Check sibling contracts at release time. Keep lifecycle dates out of the verdict. Add history only on request in Map detail.

Evidence comes from local source, generated files and fixtures. The sibling revisions are Edda `24f7f23` and Bifrost `3de14e7`. This review did not check deployed files or measure live failure rates.

## 1. Edda owns lifecycle facts

I compared the sorted `models` objects in Edda's `public/kvasir-map.json` and Kvasir's `kvasir/edda_map.json`. All 27 entries match. Only `generatedAt` differs (December 14 vs December 12). Both files give the same HTTPS `origin`. Edda's `scripts/generate-model-pages.mjs` exports each canonical key with `id`, `name`, `url`, `releaseDate` and `cardDate`. Neither date denotes retirement. The export has no vendor ID, lifecycle status or events. Kvasir's `edda.py` drops releaseDate and derives vendor from `vendor`, four overrides or `vendor_of`.

Edda's `src/data/models.json` and `src/modelPage.ts` carry more information. Of the 27 linked records, 22 are current, four are legacy and one is deprecated. Only Gemini 4 Argon has dated events. Its card records API deprecation on December 1, routing to Carbon on December 15 and removal from the AI Studio selector on December 15. All three use surface `api`. **None gives a Copilot shutdown date.** The selector example also shows why the surface alone cannot explain a removal.

| Option | Operation | Cost and failure behaviour |
|---|---|---|
| Release preparation (recommended) | Run one validator on an explicit file or the fixed Edda HTTPS export. Package the result with the release. | No runtime calls or DB change. Updates wait for a release. Keep the last valid bundle on failure and report its date. |
| Periodic sync | Once daily, use a conditional GET with ETag or Last-Modified. Validate a 200 before an atomic SQLite replacement. A 304 updates only check time. | Faster updates, another schedule, migration and stale state. Serve the last valid payload, then the bundle on a cold start. Never fetch in a view request. |

Use the release job to stage the validated file in the build tree before packaging. Keep the tracked bundle as an offline seed. Archive the exact staged file with the release and use the last valid release artifact as the next fallback before the seed. Compare canonical content without `generatedAt`. Reuse the previous file on equality. This avoids manual map commits. If artifact storage is unavailable, have the job open an automated change only for semantic differences. Run the package tests against the staged file. Keep normal tests offline.

Reject duplicate JSON keys, empty maps, unexpected origin, invalid calendar dates, duplicate IDs, unsafe slugs and any key or URL that fails `tests/test_edda_bridge.py`. Require the exact HTTPS URL built from the ID. Reject a partial export if a previous key disappears until a reviewer confirms the removal. Test a date-only update, a new model, truncation, a foreign URL and an unavailable source. Report rejected updates separately from benchmark health.

**UI decision.** Keep the existing card link today. Ask Edda to export optional `vendorId` and typed lifecycle events with kind, date, exact scope, source URL and verification date. Adapt vendorId to the existing vendor field after checking agreement. Retain the old fallback for old bundles. Keep events in a separate keyed object so the strict card shape survives. Accept only documented event kinds with precise scope and a verified public vendor source. Link via the validated Edda card. Skip unsupported events. Never infer shutdown from routing, legacy status, removal or an announcement.

Show one dated line in Map detail for the nearest confirmed deprecation or shutdown in the next 30 UTC days. Include the affected service and verification date. Hide expired warnings and events verified more than 30 days ago. These windows are proposed defaults. Keep the link for all other cases. No card or table banners, availability changes or score adjustments. Reconsider daily sync only if a release delay causes a missed notice.

## 2. Bifrost owns the comparator

I parsed all 68 rows of `tests/fixtures/artificialanalysis-coding-agents.html` with `aa_agents.parse`. The 17 distinct harness names below cover the fixture. The right side comes from `src/data/harness-compare.json` and Kvasir's `agents.py`.

| AA harness | Bifrost treatment |
|---|---|
| antigravity-cli, claude-code, deepseek-harness, mistral-vibe, opencode, pi, qwen-code | Same ID for each |
| codex | codex-cli |
| grok-build | cursor-agent, still labelled Grok Build CLI (formerly Cursor Agent CLI) |
| copilot-cli | Fixed comparison anchor. A self-pair opens the generic organisation view. |
| devin-cli, devin-fusion-cli, kimi-code-cli, mini-swe-agent, mirror, muse-code, zcode | Generic organisation view. No verified mapping. |

All nine mapped targets and the anchor exist. The seven other comparator IDs are `cline`, `hermes`, `goose`, `kilo-cli`, `oh-my-pi`, `deep-agents` and `kiro-cli`. The broader `harnesses.json` also lists `acp-protocol`, which cannot be compared.

The provider filter accepts `github-copilot`, `claude-plan`, `chatgpt-plan`, `google-ai-plan`, `opencode-go`, `aws-bedrock`, `google-vertex`, `azure-foundry`, `custom-gateway` and `local-models`. Of the seven policy IDs, only `github-copilot` and `opencode-go` overlap. Never pass `chatgpt-plus`, `claude-pro`, `google-ai-pro`, `cursor` or `api-keys` as providers.

Use the fixed origin and path `https://bifrost.blinkneuron.eu/harnesses/`. Check these decoded states in release preparation.

- Organisation pair — `#mode=org&cmp=copilot-cli%2Ccodex-cli`. The generic fallback is `#mode=org`. It can display Bifrost defaults.
- Personal — `#mode=ind&providers=chatgpt-plan%2Cclaude-plan%2Cgoogle-ai-plan&sanctioned=1&cmp=codex-cli%2Cclaude-code%2Cantigravity-cli`. Mode alone also selects Copilot and leaves sanctioned-only off. This link describes control planes. It proves no effort entitlement.

Bifrost's `src/core/harnessFilter.ts` defaults an unknown mode to organisation and drops unknown providers. In `src/harnessesPage.ts`, unknown comparison IDs disappear. Two surviving IDs silently turn a triple into a pair. Fewer than two restore OpenCode, Copilot CLI and Claude Code. Four is the maximum. Kvasir's `web/js/links.js` checks origin and path, then infers a pair from the substring `&cmp=`. A reordered fragment can change its label. Navigation checks in `tests/test_siblings.py` cannot detect a semantic mismatch.

Pin a small expected-state fixture in Kvasir. Parse fragments with URLSearchParams, reject credentials, unexpected query strings and duplicate parameters, and check exact mode, ordered IDs and provider set. Test every mapping, self, unknown, reordered parameters and both Personal failure cases (lost provider and lost harness). At release time, run those URLs through a local Bifrost build and assert the resulting controls and column headings. Check the Grok alias by label too. Record the sibling revision. No runtime dependency or sibling checkout in unit tests.

**One extra link.** In the two-variant Map comparison, show “Compare harness controls in Bifrost” only when both selected model and effort pairs have exact identified Coding Agent runs with distinct verified harness IDs. Reuse the existing best-run rule and server mapping, including the anchor. Build `#mode=org&cmp=<left>%2C<right>` in selection order for the organisation view. Omit the link for nearest efforts, ties without a unique winner, missing data or identical harnesses. Keep Personal on its explicit three-plan link. No new role-card row.

## 3. Count attempts and retry one transient failure

The brief reports 133 failures in 662 AA attempts and 5 in 25 Coding Agent attempts. Those totals cannot identify a current outage or its cause. In `db.source_status`, last_run includes failures (MAX started_at). The latest ID determines the warning. Correct the scheduler docstring. Today `collect_source` truncates exception text to 500 characters. Truncation does not remove secrets.

**Storage.** During DB initialization, inspect `PRAGMA table_info(source_run)` inside a write transaction. Add only missing nullable columns `stage TEXT`, `http_class INTEGER`, `retry_at TEXT` and `retry_of INTEGER`. Use existing `error` for a closed category code on new failures. The old writer can still insert rows. Do not rewrite history. A null stage on an old failure means unknown. Store UTC timestamps with the existing precision. Keep one row per completed attempt, including a retry.

- Tag the failing boundary in the fetch wrapper. AA stages are board, variant, release, off_board and merge. Coding Agents uses agents_page. Use fetch for other collectors and archive for DB writes. Preserve the underlying exception type through chaining. Keep pure parsers unchanged.
- Classify timeouts and temporary connection or read failures as transport, HTTP status errors as upstream (store status class 4 or 5), malformed data and guard violations as invalid_data, storage failures as storage and everything else as unknown. Leave the class null without an HTTP error. Record stage and category separately. Keep the special off-board 404 skip. An empty 200 still fails. Preserve every minimum, identity and version check.
- Map codes to fixed public messages in one place. Expose category, stage and class only from allowlists. Preserve a safe string in last_error and the refresh error field. Apply this to legacy rows, health, view, nested drift_history and operator refresh. Never echo exception text, URLs, headers, bodies or tokens. Log only source, run ID, stage, class, category and exception type locally. If logging to SQLite fails, emit a local storage error and avoid recursive writes.
- Extend the existing aggregation with conditional counts for failures and attempts started in each rolling 7-day and 30-day UTC window, inclusive at the lower bound. Count consecutive failures after the greatest successful ID per source, or all failures if none succeeded. Include retries in both totals and denominators. A successful unchanged reading clears the streak and warning. Preserve lifetime counts, last good data, capture age and health semantics. Put the counts in source detail. Keep chips compact.

**Schedule.** Limit the first rollout to artificialanalysis and aa-agents. Use one shared next-due calculation for `scheduler.due` and `api._next_run`. Under the existing single-process LOCK, read the latest row again on each 60-second tick. Use the same lock for manual collections.

1. For a first failure during HTTP transport or a transient 5xx (500, 502, 503, 504), persist retry_at with the failure row. Use finish time plus five minutes, or a later valid Retry-After. Exclude certificate and configuration errors, all 4xx including 429, parser ValueError, archive errors and retired sources. Never sleep through the delay under LOCK.
2. If the delay reaches the normal due time, skip the extra attempt. Respect a longer server delay by postponing the regular poll to that time. A non-null deadline before regular due means retry. A later deadline means deferred regular poll. Apply server backoff even to a failed retry. Old rows without deadlines keep normal scheduling.
3. At the deadline claim the retry by clearing retry_at on the still-latest parent ID in a conditional transaction. Only the successful claimant runs the full collector with retry_of set to that ID. A restart before claim preserves the deadline. A crash after claim can lose the extra attempt but cannot repeat it. The regular interval remains the recovery path.
4. A retry never schedules another retry. Resume the normal interval from its start. A newer manual run supersedes a pending retry. If manual refresh consumes a pending retry, tag it with the same parent and enforce server backoff. Keep operator auth and rate limits. Capture the recommendation once after the batch as today.

**Offline acceptance.** Migrate an old DB twice. Seed a legacy error with a fake token and verify all response paths. Test window boundaries, same-second IDs, no successes and recovery with unchanged rows. Use a fake clock and mock transport for timeout → success, 503 → 502 → regular interval, delayed 503, parser rejection, 403, 429 and both off-board cases. Restart before and after claim, race two ticks with refresh and verify one extra attempt at most. Check that another source can run during the delay and a failed fetch writes no snapshot.

## 4. Remove AI Stupid Level polling in one isolated change

| Location | Change and retained contract |
|---|---|
| `collectors/stupidlevel.py` | Delete fetch, fetch_history, both score endpoints, history URL and signup/key messages. Keep parse, _num, MIN_ROWS, SITE_URL, identity and labels. The archived chip and fixture seeds import the module. |
| `collectors/__init__.py`, `recommend.py` | Keep both retired IDs in RETIRED_SOURCES, the archived page entry and exclusion from MODULES. Keep the derived DRIFT_LIVE false and the archived age reference. |
| `collect.py`, `scheduler.py` | Delete _store_dashboard_points, the dashboard write branch, backfill_drift, with_backfill and its call, backfill imports, due branch and obsolete comments. Poll MODULES only. Keep BACKFILL_SOURCE, DRIFT_SERIES and DASHBOARD_SERIES as read identifiers in their current location for compatibility. |
| `config.py`, `api.py` | Remove interval_stupidlevel and stupidlevel_api_key. Keep _secret and refresh_token. Keep interval_backfill (default 360 minutes) as legacy metadata and read it directly in drift_history. Drop both retired scheduler interval entries. Preserve retired, last_run, last_point and existing status fields. No future poll. |
| `deploy/install-unraid.sh`, project guidance | Remove KV_ASL_KEY, the obsolete KV_SECRETS assignment and the key write block. Its redirection can replace shared secrets.env. Leave deployed files untouched. Document refresh-token lookup instead. |

Keep snapshots, source_run and drift_history intact. Preserve `/api/history?source=stupidlevel&model=<key>` and `/api/drift/{model_key}` for both aisl-run and aisl-dashboard. Check with dated fixtures in the requested window. Never combine these series.

Keep the two parser tests in `tests/test_collectors.py`. Replace the 401 and keyed-v1 network tests with registry and no-network checks. In `tests/test_api.py`, replace the overdue backfill test with a live-source due test, remove fake backfill hooks, and keep the lock race and empty-archive checks. Assert the exact set of polled sources at boot and refresh. Retain the interval response assertion and test the override. Move file, bare key and environment precedence tests to KVASIR_REFRESH_TOKEN. Assert archived chip, both read paths, drift_live false and unchanged picks with extreme archived drift. Run the full offline suite before integration.

## 5. Yes to a short history in Map detail

Budget explains why a pick changed. It cannot answer whether the same variant became cheaper while the pick stayed fixed. Use a collapsed “Score and cost history” disclosure inside `#chart-detail` for one selected variant. No chart library, SVG or new endpoint.

- On first open, request `/api/history?source=artificialanalysis&model=<key>&effort=<effort>&days=90` with encoded parameters. Skip missing effort. Verify the response key, source and effort and each point's effort. Ignore a late response after selection changes. Keep errors local with a retry button.
- `db.history` returns observations ordered by capture time. A change elsewhere can repeat this variant. In chronological order, split at every benchmark_version transition, even A → B → A. Treat unknown versions as gaps. Never compare across a gap. Suppress conflicting same-time readings if order is ambiguous.
- Within each segment collapse adjacent identical (score, cost_uusd) pairs. Keep the first observation and each change, including cost-only changes. Show at most five latest milestones with a version heading for each visible segment. Label every row with UTC date, model, effort, score and USD per index task. Format integer micro-dollars only at display time. Use “Unpriced” for absent cost and “No score” for absent score. Never substitute zero or infer continuity between snapshots.
- Show a single reading as such. If there are no comparable readings, say so. No trend arrows or cross-version deltas. Test unchanged duplicates, two efforts, a price change, missing cost, a version-only snapshot, unknown version, return to an earlier version, empty results and rapid selection changes. Opening Budget or selecting a point alone must send no history request.
