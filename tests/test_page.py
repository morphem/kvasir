"""Static and Node ESM contracts of the page (web/index.html, web/app.js, web/js/*.js).

The browser checks (screens, legacy links, phone viewport, card-to-map jump, 2-variant compare,
and cold start) are in tools/check_screens.py and run with tools/x1-run.
"""

import json
import pathlib
import re
import shutil
import subprocess

import pytest

from kvasir import agents, changelog

WEB = pathlib.Path(__file__).parents[1] / "web"
JS_DIR = WEB / "js"
HTML = (WEB / "index.html").read_text(encoding="utf-8")
ENTRY = (WEB / "app.js").read_text(encoding="utf-8")
ALL_JS = "\n".join(
    p.read_text(encoding="utf-8") for p in [WEB / "app.js", *sorted(JS_DIR.glob("*.js"))]
)
SHARED_MODULES = {"format.js", "view.js", "compare.js", "dom.js", "links.js", "navigation.js", "shell.js", "history.js"}
PANEL_MODULES = {"verdict.js", "budget.js", "map.js", "models.js", "agents.js", "sources.js"}


def _node(code: str) -> str:
    return subprocess.run(
        ["node", "--input-type=module", "-e", code],
        cwd=str(JS_DIR),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_five_panels_in_the_page_and_the_script():
    sections = re.findall(r'<section[^>]*data-panel="([a-z]+)"', HTML)
    assert sections == ["map", "budget", "agents", "models", "method"]
    assert set(sections) == changelog.PANELS
    # The ladder and the archived drift moved into panels; their old anchors still resolve.
    assert 'id="ladder-fold"' in HTML and 'id="archived-drift"' in HTML
    assert 'id="toggle-ladder"' not in HTML and "everyVariant" not in ALL_JS
    assert 'id="compare"' in HTML and 'id="compare-status"' in HTML


def test_module_entry_and_one_way_import_boundaries():
    assert '<script type="module" src="/app.js?v=' in HTML
    assert sorted(p.name for p in JS_DIR.glob("*.js")) == sorted(SHARED_MODULES | PANEL_MODULES)
    for panel in PANEL_MODULES:
        src = (JS_DIR / panel).read_text(encoding="utf-8")
        imports = re.findall(r'from\s+"([^"]+)"', src)
        assert all(imp.startswith("./") and imp.endswith(".js") for imp in imports), (panel, imports)
        targets = {imp.removeprefix("./") for imp in imports}
        assert "app.js" not in targets
        assert not (targets & PANEL_MODULES), (panel, targets & PANEL_MODULES)


def test_drift_is_no_longer_a_column_or_in_the_description():
    description = re.search(r'<meta name="description" content="([^"]+)"', HTML).group(1)
    assert "drift" not in description.lower() and "Stupid" not in description
    models = HTML[HTML.index('<table id="models">'):]
    models = models[: models.index("</table>")]
    assert ">Drift<" not in models
    assert "driftBadge" not in ALL_JS
    assert '\n      "drift",' not in ALL_JS  # the property-sheet row


def test_static_assets_carry_the_changelog_version():
    assert re.findall(r'\?v=([0-9.]+)"', HTML) == [changelog.VERSION, changelog.VERSION]


def test_the_model_link_never_opens_the_full_board_by_itself():
    load = ENTRY[ENTRY.index("async function load("):]
    load = load[: load.index("\n}\n")]
    assert "setShowAll(true)" not in load
    assert "fetchView(true)" not in load


def test_coding_agents_heading_and_bifrost_origin():
    agents_js = (JS_DIR / "agents.js").read_text(encoding="utf-8")
    links_js = (JS_DIR / "links.js").read_text(encoding="utf-8")
    assert "Best coding agent we can start" not in ALL_JS
    assert "Highest measured run for an enabled model" in agents_js
    origin = re.search(r'const BIFROST_ORIGIN = "([^"]+)"', links_js).group(1)
    path = re.search(r'const BIFROST_PATH = "([^"]+)"', links_js).group(1)
    assert agents.BIFROST_HARNESSES == f"{origin}{path}"
    # Written through the DOM, never through innerHTML.
    link = links_js[links_js.index("export function renderBifrostLink"):]
    assert "innerHTML" not in link and "textContent" in link


SHARED = [
    # (architect, worker, subagent) as (key, effort, effort label); the expected phrases.
    (
        ("plan", "max", "Max"), ("astra", "medium", "Medium"), ("astra", "medium", "Medium"),
        ["Use Astra · Medium for both loops."], ["other effort", "Same model and effort"],
    ),
    (
        ("astra", "max", "Max"), ("astra", "medium", "Medium"), ("astra", "medium", "Medium"),
        ["Use Astra · Medium for both loops.", "the architect runs it at Max"],
        ["Same model and effort as the architect"],
    ),
    (
        ("astra", "max", "Max"), ("astra", "medium", "Medium"), ("sol", "high", "High"),
        ["Same model, other effort: the architect runs it at Max."], ["both loops"],
    ),
    (
        ("plan", "max", "Max"), ("astra", "medium", "Medium"), ("sol", "high", "High"),
        [], ["both loops", "other effort"],
    ),
    (
        ("astra", "medium", "Medium"), ("astra", "medium", "Medium"), None,
        ["Same model and effort as the architect"], ["both loops"],
    ),
]


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
@pytest.mark.parametrize("architect, worker, subagent, present, absent", SHARED)
def test_the_worker_names_exact_peers_apart_from_other_efforts(architect, worker, subagent, present, absent):
    def seat(spec):
        if spec is None:
            return {"pick": None}
        key, effort, effort_label = spec
        return {"pick": {"key": key, "effort": effort, "effort_label": effort_label,
                         "label": f"{key.capitalize()} · {effort_label}"}}

    roles = {"architect": seat(architect), "worker": seat(worker), "subagent": seat(subagent)}
    text = _node(
        'import { sharedPickText } from "./view.js";\n'
        f"const roles = {json.dumps(roles)};\n"
        "process.stdout.write(sharedPickText(roles, roles.worker.pick));"
    )
    for phrase in present:
        assert phrase in text
    for phrase in absent:
        assert phrase not in text
    if not present:
        assert text == ""


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
@pytest.mark.parametrize(
    "seconds, expected",
    [(182, "≥ 3.03 min"), (180, "≥ 3.0 min"), (90, "≥ 1.5 min"), (361, "≥ 6.02 min"), (720, "≥ 12 min")],
)
def test_a_time_next_to_a_limit_is_never_rounded_across_it(seconds, expected):
    text = _node(
        'import { timeText } from "./format.js";\n'
        f"const c = {{ speed: {{ task_seconds: {seconds}, task_minutes: {round(seconds / 60, 1)}, "
        "task_minutes_floor_from: 'low' } };\n"
        "process.stdout.write(timeText(c, [3, 6]));"
    )
    assert text == expected


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_compare_delta_rules_suppress_incomparable_measurements():
    out = _node(
        'import { compareVariants, codingDelta, metricDelta, measured } from "./compare.js";\n'
        "const res = {\n"
        "  floor: metricDelta(measured(3.0, '3.0 min'), measured(5.0, '≥ 5.0 min', { floor: true })), \n"
        "  borrowed: metricDelta(measured(80, '80 tok/s', { borrowed: true }), measured(90, '90 tok/s')), \n"
        "  missing: metricDelta(measured(null, 'not run'), measured(42, '42.0')), \n"
        "  ok: metricDelta(measured(40.0, '40.0'), measured(45.5, '45.5')), \n"
        "  sameHarness: codingDelta(\n"
        "    { exact: true, run: { harness: 'codex', version: '2.1', score: 45.4 } },\n"
        "    { exact: true, run: { harness: 'codex', version: '2.1', score: 47.5 } }\n"
        "  ),\n"
        "  diffHarness: codingDelta(\n"
        "    { exact: true, run: { harness: 'codex', version: '2.1', score: 45.4 } },\n"
        "    { exact: true, run: { harness: 'claude-code', version: '2.1', score: 58.2 } }\n"
        "  ),\n"
        "  nearest: codingDelta(\n"
        "    { exact: false, run: { harness: 'codex', version: '2.1', score: 45.4 } },\n"
        "    { exact: true, run: { harness: 'codex', version: '2.1', score: 47.5 } }\n"
        "  ),\n"
        "  diffVersion: codingDelta(\n"
        "    { exact: true, run: { harness: 'codex', version: '2.0', score: 45.4 } },\n"
        "    { exact: true, run: { harness: 'codex', version: '2.1', score: 47.5 } }\n"
        "  ),\n"
        "};\n"
        "const view = {\n"
        "  credit_usd: 0.01,\n"
        "  frontiercode_label: 'FrontierCode-AA 2.0',\n"
        "  coding_agents: {\n"
        "    benchmark_version: '2.1',\n"
        "    rows: [\n"
        "      { key: 'a', effort: 'high', effort_label: 'High', harness: 'codex', harness_label: 'Codex', score: 45.4, wall_minutes: 10.2, fallback_rate: 0 },\n"
        "      { key: 'b', effort: 'high', effort_label: 'High', harness: 'codex', harness_label: 'Codex', score: 49.0, wall_minutes: 12.1, fallback_rate: 0 },\n"
        "    ],\n"
        "  },\n"
        "};\n"
        "const a = { key: 'a', effort: 'high', effort_label: 'High', label: 'A · High', score: 55, automation_bench: 60, terminal_bench: 62, frontiercode: 40, priced: true, cost_usd: 1.0, cost_uusd: 1000000, speed: { task_seconds: 180, task_minutes: 3.0, tokens_per_second: 80, measured_effort: 'high', first_answer_seconds: 5 } };\n"
        "const b = { key: 'b', effort: 'high', effort_label: 'High', label: 'B · High', score: 58, automation_bench: 64, terminal_bench: 66, frontiercode: 44, priced: true, cost_usd: 1.5, cost_uusd: 1500000, speed: { task_seconds: 240, task_minutes: 4.0, task_minutes_floor_from: 'low', tokens_per_second: 90, measured_effort: 'low', first_answer_seconds: 8 } };\n"
        "res.full = compareVariants(a, b, { view, ceilings: [3, 6] });\n"
        "process.stdout.write(JSON.stringify(res));"
    )
    data = json.loads(out)
    assert data["floor"] == {"value": None, "reason": "lower bound"}
    assert data["borrowed"] == {"value": None, "reason": "other effort"}
    assert data["missing"] == {"value": None, "reason": "missing"}
    assert data["ok"]["text"] == "+5.5"
    assert data["sameHarness"]["text"] == "+2.1"
    assert data["diffHarness"] == {"value": None, "reason": "different harness"}
    assert data["nearest"] == {"value": None, "reason": "nearest effort"}
    assert data["diffVersion"] == {"value": None, "reason": "different index version"}
    assert data["full"]["coding"]["delta"]["text"] == "+3.6"
    rows = {r["id"]: r for r in data["full"]["rows"]}
    assert rows["time"]["delta"]["reason"] == "lower bound"
    assert rows["speed"]["delta"]["reason"] == "other effort"
    assert rows["intelligence"]["delta"]["text"] == "+3.0"


# ---- score and cost history (EXP-03 section 5) ----

HISTORY_CASES = r"""
import { summarizeHistory, historyUrl, historyMatches } from "./history.js";
const p = (t, score, cost, version = "4.3", effort = "high") =>
  ({ captured_at: `2026-${t}:00+00:00`, effort, score, cost_uusd: cost, benchmark_version: version });
const opts = { key: "opus-5.5", effort: "high" };
const out = {
  unchanged: summarizeHistory([p("10-01T00:00", 60, 2000000), p("10-02T00:00", 60, 2000000), p("10-03T00:00", 60, 2000000)], opts),
  efforts: summarizeHistory([p("10-01T00:00", 60, 2000000), p("10-01T00:00", 50, 900000, "4.3", "low"), p("10-02T00:00", 61, 2000000)], opts),
  costOnly: summarizeHistory([p("10-01T00:00", 60, 2000000), p("10-02T00:00", 60, 1500000)], opts),
  missing: summarizeHistory([p("10-01T00:00", null, null), p("10-02T00:00", 60, null), p("10-03T00:00", 60, 2500000)], opts),
  versionOnly: summarizeHistory([p("10-01T00:00", 60, 2000000, "4.3"), p("10-02T00:00", 60, 2000000, "4.4")], opts),
  unknownGap: summarizeHistory([p("10-01T00:00", 60, 2000000), p("10-02T00:00", 70, 1000000, null), p("10-03T00:00", 60, 2000000)], opts),
  aba: summarizeHistory([p("10-01T00:00", 60, 1, "A"), p("10-02T00:00", 61, 1, "B"), p("10-03T00:00", 60, 1, "A")], opts),
  empty: summarizeHistory([], opts),
  noEffort: summarizeHistory([p("10-01T00:00", 60, 1)], { key: "opus-5.5", effort: "" }),
  conflict: summarizeHistory([p("10-01T00:00", 60, 1), p("10-01T00:00", 62, 1), p("10-02T00:00", 63, 1)], opts),
  many: summarizeHistory([1, 2, 3, 4, 5, 6, 7].map((d) => p(`10-0${d}T00:00`, 50 + d, 1000000)), opts),
  unordered: summarizeHistory([p("10-03T00:00", 62, 1), p("10-01T00:00", 60, 1)], opts),
  url: historyUrl("gpt-6 sol&x", "x high"),
  urlNoEffort: historyUrl("gpt-6", null),
  match: historyMatches({ source: "artificialanalysis", model_key: "a", effort: "high", points: [] }, { key: "a", effort: "high" }),
  staleKey: historyMatches({ source: "artificialanalysis", model_key: "b", effort: "high", points: [] }, { key: "a", effort: "high" }),
  otherSource: historyMatches({ source: "aa-agents", model_key: "a", effort: "high", points: [] }, { key: "a", effort: "high" }),
};
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_history_summary_keeps_changes_within_one_version_only():
    out = json.loads(_node(HISTORY_CASES))
    rows = lambda s: [(r["date"], r["scoreText"], r["costText"]) for seg in s["segments"] for r in seg["rows"]]  # noqa: E731
    assert rows(out["unchanged"]) == [("2026-10-01", "60.0", "$2.00")]
    assert out["unchanged"]["readings"] == 3 and out["unchanged"]["milestones"] == 1
    assert rows(out["efforts"]) == [("2026-10-01", "60.0", "$2.00"), ("2026-10-02", "61.0", "$2.00")]
    assert rows(out["costOnly"]) == [("2026-10-01", "60.0", "$2.00"), ("2026-10-02", "60.0", "$1.50")]
    assert rows(out["missing"]) == [
        ("2026-10-01", "No score", "Unpriced"),
        ("2026-10-02", "60.0", "Unpriced"),
        ("2026-10-03", "60.0", "$2.50"),
    ]
    assert [s["version"] for s in out["versionOnly"]["segments"]] == ["4.3", "4.4"]
    assert rows(out["versionOnly"]) == [("2026-10-01", "60.0", "$2.00"), ("2026-10-02", "60.0", "$2.00")]
    # A reading with no version is a gap: it is not shown, and the two sides are not one run.
    assert [s["version"] for s in out["unknownGap"]["segments"]] == ["4.3", "4.3"]
    assert out["unknownGap"]["gaps"] == 1 and "70.0" not in json.dumps(rows(out["unknownGap"]))
    assert [s["version"] for s in out["aba"]["segments"]] == ["A", "B", "A"]
    assert out["empty"]["segments"] == [] and out["empty"]["milestones"] == 0
    assert out["noEffort"]["segments"] == []
    assert rows(out["conflict"]) == [("2026-10-02", "63.0", "$0.00")] and out["conflict"]["conflicts"] == 2
    assert [r[0] for r in rows(out["many"])] == [f"2026-10-0{d}" for d in range(3, 8)]
    assert out["many"]["milestones"] == 7 and out["many"]["shown"] == 5
    assert [r[0] for r in rows(out["unordered"])] == ["2026-10-01", "2026-10-03"]
    assert out["url"] == "/api/history?source=artificialanalysis&model=gpt-6+sol%26x&effort=x+high&days=90"
    assert out["urlNoEffort"] is None
    assert out["match"] is True and out["staleKey"] is False and out["otherSource"] is False


def test_history_is_requested_only_when_its_disclosure_opens():
    """Selecting a point or opening Budget sends no history request: the only caller of the
    request builder is the loader, and the loader runs from the disclosure and its Retry."""
    assert ALL_JS.count("/api/history") == 1 and "/api/history" in (JS_DIR / "history.js").read_text()
    history = (JS_DIR / "history.js").read_text(encoding="utf-8")
    assert "document" not in history and "fetch(" not in history  # pure
    map_js = (JS_DIR / "map.js").read_text(encoding="utf-8")
    assert map_js.count("historyUrl(") == 1
    calls = re.findall(r"(?<!function )loadHistory\(\)", map_js)
    assert len(calls) == 3  # the toggle, a redraw of an open disclosure, and Retry
    assert 'class="fold history-fold"' in map_js and "Score and cost history" in map_js
    assert re.search(r"<details class=\"fold history-fold\"[^>]*\$\{\s*historyOpen === id", map_js)
    for name in PANEL_MODULES - {"map.js"}:
        assert "loadHistory" not in (JS_DIR / name).read_text(encoding="utf-8"), name


# ---- Bifrost fragments (EXP-03 section 2) ----

BIFROST_CASES = r"""
import { parseBifrost, bifrostPairHref, bifrostHref, BIFROST_IDS } from "./links.js";
import { harnessCompareHref } from "./compare.js";
import fs from "node:fs";
const base = "https://bifrost.blinkneuron.eu/harnesses/";
const fixture = JSON.parse(fs.readFileSync("../../tests/fixtures/bifrost-states.json", "utf8"));
const run = (key, effort, harness, bifrost_id, score) => ({ key, effort, effort_label: effort, harness, harness_label: harness, bifrost_id, score });
const agents = (...rows) => ({ benchmark_version: "2.1", rows });
const a = { key: "a", effort: "high", effort_label: "High" };
const b = { key: "b", effort: "high", effort_label: "High" };
const out = {
  fixture: fixture.states.map((s) => parseBifrost(s.url)),
  reordered: parseBifrost(`${base}#cmp=copilot-cli%2Ccodex-cli&mode=org`),
  duplicateMode: parseBifrost(`${base}#mode=org&mode=org&cmp=copilot-cli%2Ccodex-cli`),
  duplicateCmp: parseBifrost(`${base}#mode=org&cmp=copilot-cli%2Ccodex-cli&cmp=pi%2Copencode`),
  credentials: parseBifrost("https://user:pw@bifrost.blinkneuron.eu/harnesses/#mode=org"),
  query: parseBifrost(`${base}?x=1#mode=org`),
  otherPath: parseBifrost("https://bifrost.blinkneuron.eu/other/#mode=org"),
  otherOrigin: parseBifrost("https://bifrost.example.eu/harnesses/#mode=org"),
  unknownMode: parseBifrost(`${base}#mode=team`),
  noMode: parseBifrost(`${base}#cmp=copilot-cli%2Ccodex-cli`),
  unknownParam: parseBifrost(`${base}#mode=org&x=1`),
  unknownId: parseBifrost(`${base}#mode=org&cmp=copilot-cli%2Cdevin-cli`),
  selfPair: parseBifrost(`${base}#mode=org&cmp=codex-cli%2Ccodex-cli`),
  single: parseBifrost(`${base}#mode=org&cmp=codex-cli`),
  five: parseBifrost(`${base}#mode=org&cmp=pi%2Copencode%2Ccline%2Cgoose%2Chermes`),
  orgWithProviders: parseBifrost(`${base}#mode=org&providers=claude-plan`),
  personalLostProvider: parseBifrost(`${base}#mode=ind&providers=chatgpt-plus%2Cclaude-plan&sanctioned=1&cmp=codex-cli%2Cclaude-code`),
  personalLostHarness: parseBifrost(`${base}#mode=ind&providers=claude-plan&sanctioned=1&cmp=codex-cli%2Cdevin-cli%2Cclaude-code`),
  personalNoSanction: parseBifrost(`${base}#mode=ind&providers=claude-plan&cmp=codex-cli%2Cclaude-code`),
  personalNoProviders: parseBifrost(`${base}#mode=ind&sanctioned=1&cmp=codex-cli%2Cclaude-code`),
  pair: bifrostPairHref("claude-code", "codex-cli"),
  pairSelf: bifrostPairHref("codex-cli", "codex-cli"),
  pairUnknown: bifrostPairHref("codex-cli", "devin-cli"),
  pairMissing: bifrostPairHref(null, "codex-cli"),
  href: bifrostHref(`${base}#mode=org`),
  ids: [...BIFROST_IDS],
  compareDistinct: harnessCompareHref(
    agents(run("a", "high", "claude-code", "claude-code", 60), run("b", "high", "codex", "codex-cli", 55)), a, b),
  compareSame: harnessCompareHref(
    agents(run("a", "high", "codex", "codex-cli", 60), run("b", "high", "codex", "codex-cli", 55)), a, b),
  compareNearest: harnessCompareHref(
    agents(run("a", "high", "claude-code", "claude-code", 60), run("b", "low", "codex", "codex-cli", 55)), a, b),
  compareUnmapped: harnessCompareHref(
    agents(run("a", "high", "devin-cli", null, 60), run("b", "high", "codex", "codex-cli", 55)), a, b),
  compareMissing: harnessCompareHref(agents(run("a", "high", "claude-code", "claude-code", 60)), a, b),
  compareTie: harnessCompareHref(
    agents(run("a", "high", "claude-code", "claude-code", 60), run("a", "high", "pi", "pi", 60), run("b", "high", "codex", "codex-cli", 55)), a, b),
  compareAnchor: harnessCompareHref(
    agents(run("a", "high", "copilot-cli", "copilot-cli", 60), run("b", "high", "codex", "codex-cli", 55)), a, b),
};
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_bifrost_fragments_are_decoded_strictly():
    out = json.loads(_node(BIFROST_CASES))
    expected = json.loads((pathlib.Path(__file__).parent / "fixtures" / "bifrost-states.json").read_text())
    for state, want in zip(out["fixture"], expected["states"]):
        assert state is not None, want["url"]
        assert {k: state[k] for k in ("mode", "cmp", "providers", "sanctioned")} == {
            k: want[k] for k in ("mode", "cmp", "providers", "sanctioned")
        }
    assert out["reordered"]["cmp"] == ["copilot-cli", "codex-cli"] and out["reordered"]["mode"] == "org"
    for refused in (
        "duplicateMode", "duplicateCmp", "credentials", "query", "otherPath", "otherOrigin", "unknownMode",
        "noMode", "unknownParam", "unknownId", "selfPair", "single", "five", "orgWithProviders",
        "personalLostProvider", "personalLostHarness", "personalNoSanction", "personalNoProviders",
    ):
        assert out[refused] is None, refused
    assert out["pair"] == "https://bifrost.blinkneuron.eu/harnesses/#mode=org&cmp=claude-code%2Ccodex-cli"
    assert out["pairSelf"] is None and out["pairUnknown"] is None and out["pairMissing"] is None
    assert out["href"] == "https://bifrost.blinkneuron.eu/harnesses/#mode=org"
    # Every id the server maps to, and the anchor, is one the page accepts.
    assert set(agents.BIFROST_IDS.values()) | {agents.BIFROST_COPILOT} <= set(out["ids"])


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_the_map_comparison_links_two_distinct_exact_harnesses_only():
    out = json.loads(_node(BIFROST_CASES))
    assert out["compareDistinct"] == "https://bifrost.blinkneuron.eu/harnesses/#mode=org&cmp=claude-code%2Ccodex-cli"
    assert out["compareAnchor"] == "https://bifrost.blinkneuron.eu/harnesses/#mode=org&cmp=copilot-cli%2Ccodex-cli"
    for omitted in ("compareSame", "compareNearest", "compareUnmapped", "compareMissing", "compareTie"):
        assert out[omitted] is None, omitted
    assert "Compare harness controls in Bifrost" in (JS_DIR / "map.js").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_every_server_built_bifrost_link_passes_the_strict_reader():
    urls = sorted(
        {agents.bifrost_url(h) for h in [*agents.BIFROST_IDS, "copilot-cli", "devin-cli", None]}
        | {agents.bifrost_pair_url("claude-code", "codex")}
    )
    code = (
        'import { parseBifrost } from "./links.js";\n'
        f"const urls = {json.dumps(urls)};\n"
        "process.stdout.write(JSON.stringify(urls.map((u) => parseBifrost(u) && parseBifrost(u).href)));"
    )
    assert json.loads(_node(code)) == urls


def test_public_search_pages():
    from xml.etree import ElementTree

    base = "https://kvasir.blinkneuron.eu/"
    assert 'href="./method/"' in HTML
    assert f"Sitemap: {base}sitemap.xml" in (WEB / "robots.txt").read_text()
    urls = ElementTree.parse(WEB / "sitemap.xml").findall(".//{*}loc")
    assert [url.text for url in urls] == [base, base + "method/"]
    for url in urls:
        page = WEB / url.text.removeprefix(base) / "index.html"
        assert f'<link rel="canonical" href="{url.text}">' in page.read_text()


def test_personal_subscriptions_switch_takes_the_tier_place():
    deck = HTML[HTML.index('<div class="deck">'):]
    deck = deck[: deck.index('<p id="tier-note">')]
    assert '<div class="tier-tabs" id="plan-tabs" role="group" aria-label="Subscriptions" hidden></div>' in deck
    assert "plans-line" not in HTML and "plans-line" not in ALL_JS
    verdict = (JS_DIR / "verdict.js").read_text(encoding="utf-8")
    # Native checkboxes in labels, dressed like the tier radios; both doors share one action.
    assert '<input type="checkbox" name="plan"' in verdict
    assert 'actions.togglePause(sub.id, { from: "deck" })' in verdict
    assert "actions.togglePause(button.dataset.pause)" in (JS_DIR / "budget.js").read_text(encoding="utf-8")
    assert "for this session" not in ALL_JS and "this session only" not in ALL_JS


def test_paused_plans_are_remembered_in_this_browser_and_never_shared():
    from kvasir import personal

    assert 'const PAUSED_STORAGE_KEY = "kvasir.paused";' in ENTRY
    ids = json.loads(re.search(r"const PLAN_IDS = (\[[^\]]*\]);", ENTRY).group(1))
    assert ids == list(personal.PLAN_IDS)
    returning = re.search(r"returningKeys: \[([^\]]*)\]", ENTRY).group(1)
    assert "PAUSED_STORAGE_KEY" in returning
    # Saved on a toggle, read when Personal opens (from the address or the audience switch).
    toggle = ENTRY[ENTRY.index("  togglePause("):]
    toggle = toggle[: toggle.index("\n  },")]
    assert "store(PAUSED_STORAGE_KEY" in toggle
    assert 'paused: id === "personal" ? storedPaused() : new Set()' in ENTRY
    assert 'if (state.lens === "personal") state.paused = storedPaused();' in ENTRY
    # A stored id outside the known plans is dropped, never sent to the API.
    stored = ENTRY[ENTRY.index("function storedPaused()"):]
    assert "PLAN_IDS.filter" in stored[: stored.index("\n}\n")]
    sync = ENTRY[ENTRY.index("function syncUrl()"):]
    assert "paused" not in sync[: sync.index("\n}\n")]


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_zero_selected_subscriptions_say_so():
    out = _node(
        'import { NONE_SELECTED, noneSelected } from "./view.js";\n'
        "const subs = (p) => p.map((paused, i) => ({ id: `p${i}`, paused }));\n"
        "process.stdout.write(JSON.stringify([NONE_SELECTED,\n"
        "  noneSelected({ lens: 'personal', subscriptions: subs([true, true, true]) }),\n"
        "  noneSelected({ lens: 'personal', subscriptions: subs([true, false, true]) }),\n"
        "  noneSelected({ lens: 'personal', subscriptions: [] }),\n"
        "  noneSelected({ lens: 'organisation', subscriptions: subs([true]) })]));"
    )
    assert json.loads(out) == ["Select at least one subscription", True, False, False, False]
    for panel in ("verdict.js", "budget.js"):
        assert "NONE_SELECTED" in (JS_DIR / panel).read_text(encoding="utf-8"), panel


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_families_keep_available_aa_deprecated_models_on_chart_lines():
    out = _node(
        'import { families } from "./view.js";\n'
        "const view = { candidates: [\n"
        "  { key: 'opus-5.6', effort: 'high', label: 'Opus 5.6 · High', available: true, deprecated: false },\n"
        "  { key: 'opus-5.5', effort: 'high', label: 'Opus 5.5 · High', available: true, deprecated: true },\n"
        "  { key: 'old-retired', effort: 'high', label: 'Old Retired · High', available: false, deprecated: true },\n"
        "] };\n"
        "process.stdout.write(JSON.stringify(families(view).map((f) => f.key)));"
    )
    assert json.loads(out) == ["opus-5.5", "opus-5.6"]


def test_every_style_token_is_defined():
    sources = "\n".join(
        [HTML, ALL_JS, *(p.read_text(encoding="utf-8") for p in sorted(WEB.glob("*.css")))]
    )
    used = set(re.findall(r"var\((--[a-z0-9-]+)", sources))
    defined = set(re.findall(r"(--[a-z0-9-]+)\s*:", sources))
    assert used <= defined, sorted(used - defined)


@pytest.mark.parametrize(
    "architect,worker,subagent,expected",
    [
        (("a", "max"), ("a", "high"), ("a", "high"), "A for everything: MAX to plan, HIGH to work and delegate."),
        (("a", "high"), ("a", "high"), ("a", "high"), "A · HIGH for everything."),
        (("a", "high"), ("b", "high"), ("a", "low"), "A · HIGH to plan, B · HIGH to work, A · LOW to delegate."),
        (("a", "max"), ("a", "high"), None, "A: MAX to plan, HIGH to work. No pick to delegate."),
        (("a", "max"), None, None, "A · MAX to plan. No pick to work or delegate."),
        (None, None, None, ""),
    ],
)
def test_the_answer_names_every_pick_with_its_effort(architect, worker, subagent, expected):
    def seat(pick):
        if pick is None:
            return {"pick": None}
        key, effort = pick
        label = f"{key.upper()} · {effort.upper()}"
        return {"pick": {"key": key, "effort": effort, "effort_label": effort.upper(), "label": label}}

    roles = {"architect": seat(architect), "worker": seat(worker), "subagent": seat(subagent)}
    out = _node(
        'import { answerText } from "./view.js";\n'
        f"process.stdout.write(answerText({json.dumps(roles)}));"
    )
    assert out == expected


def _last_switch(points, tier="heavy"):
    return json.loads(_node(
        'import { lastSwitch } from "./view.js";\n'
        f"process.stdout.write(JSON.stringify(lastSwitch({json.dumps(points)}, {json.dumps(tier)}, 'fast')));"
    ))


def _verdict(at, cost=1, **seats):
    picks = {role: {"key": "a", "effort": effort, "label": effort, "cost_uusd": cost} for role, effort in seats.items()}
    return {"captured_at": at, "plans": {"heavy": {"fast": picks}}}


def test_the_last_switch_skips_price_moves_and_missing_roles():
    points = [
        _verdict("2026-12-01T12:00:00", worker="low"),
        _verdict("2026-12-02T12:00:00", worker="high"),
        _verdict("2026-12-03T12:00:00", worker="high", cost=2),
    ]
    change = _last_switch(points)
    assert change["at"] == "2026-12-02T12:00:00" and [m["role"] for m in change["moved"]] == ["worker"]
    assert _last_switch(points, "basic") is None


def test_the_last_switch_holds_the_whole_day():
    """22 December: the architect moved at 00:27 and the loop roles at 03:27. The line named only
    the loop roles."""
    points = [
        _verdict("2026-12-20T12:00:00", architect="low", worker="low"),
        _verdict("2026-12-21T12:00:00", architect="medium", worker="low"),
        _verdict("2026-12-22T00:27:00", architect="max", worker="low"),
        _verdict("2026-12-22T03:27:00", architect="max", worker="medium"),
        _verdict("2026-12-22T09:00:00", architect="max", worker="high"),
    ]
    change = _last_switch(points)
    assert change["at"] == "2026-12-22T09:00:00"
    assert [(m["role"], m["from"]["effort"], m["to"]["effort"]) for m in change["moved"]] == [
        ("architect", "medium", "max"), ("worker", "low", "high"),
    ]


def test_a_day_that_ends_where_it_began_is_not_a_switch():
    points = [
        _verdict("2026-12-20T12:00:00", worker="low"),
        _verdict("2026-12-21T12:00:00", worker="high"),
        _verdict("2026-12-22T03:00:00", worker="max"),
        _verdict("2026-12-22T09:00:00", worker="high"),
    ]
    change = _last_switch(points)
    assert change["at"] == "2026-12-21T12:00:00" and change["moved"][0]["to"]["effort"] == "high"


def test_a_model_name_links_to_its_card_and_keeps_its_effort():
    view = {"edda_cards": {
        "a-1": {"name": "A 1", "url": "https://edda.blinkneuron.eu/models/a-1/"},
        "b-1": {"name": "B 1", "url": "https://elsewhere.example/b-1/"},
    }}
    linked, foreign, absent = json.loads(_node(
        'import { modelName } from "./links.js";\n'
        f"const view = {json.dumps(view)};\n"
        "process.stdout.write(JSON.stringify([modelName(view, 'a-1', 'A 1 · Extra High'), "
        "modelName(view, 'b-1', 'B 1 · Low'), modelName(view, 'c', '<C>')]));"
    ))
    assert 'href="https://edda.blinkneuron.eu/models/a-1/"' in linked and "<b>A 1</b> · Extra High" in linked
    assert 'aria-label="A 1 · Extra High: model card on Edda"' in linked
    # Another origin is not a card, and a name is never printed as markup.
    assert "<a" not in foreign and "<b>B 1</b> · Low" in foreign
    assert absent == '<span class="model-name"><b>&lt;C&gt;</b></span>'
