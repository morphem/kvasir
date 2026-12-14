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
SHARED_MODULES = {"format.js", "view.js", "compare.js", "dom.js", "links.js", "navigation.js", "shell.js"}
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
