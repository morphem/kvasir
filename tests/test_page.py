"""Static contracts of the page (web/index.html and web/app.js), checked without a browser.

The browser checks (screens, legacy links, the phone viewport, the cold start) are in
tools/check_screens.py and run with tools/x1-run.
"""

import json
import pathlib
import re
import shutil
import subprocess

import pytest

from kvasir import agents, changelog

WEB = pathlib.Path(__file__).parents[1] / "web"
HTML = (WEB / "index.html").read_text(encoding="utf-8")
JS = (WEB / "app.js").read_text(encoding="utf-8")


def test_five_panels_in_the_page_and_the_script():
    sections = re.findall(r'<section[^>]*data-panel="([a-z]+)"', HTML)
    assert sections == ["map", "budget", "agents", "models", "method"]
    assert set(sections) == changelog.PANELS
    # The ladder and the archived drift moved into panels; their old anchors still resolve.
    assert 'id="ladder-fold"' in HTML and 'id="archived-drift"' in HTML
    assert 'id="toggle-ladder"' not in HTML and "everyVariant" not in JS


def test_drift_is_no_longer_a_column_or_in_the_description():
    description = re.search(r'<meta name="description" content="([^"]+)"', HTML).group(1)
    assert "drift" not in description.lower() and "Stupid" not in description
    models = HTML[HTML.index('<table id="models">'):]
    models = models[: models.index("</table>")]
    assert ">Drift<" not in models
    assert "driftBadge" not in JS
    assert '\n      "drift",' not in JS  # the property-sheet row


def test_static_assets_carry_the_changelog_version():
    assert re.findall(r'\?v=([0-9.]+)"', HTML) == [changelog.VERSION, changelog.VERSION]


def test_the_model_link_never_opens_the_full_board_by_itself():
    load = JS[JS.index("async function load("):]
    load = load[: load.index("\n}\n")]
    assert "setShowAll(true)" not in load
    assert "fetchView(true)" not in load


def test_coding_agents_heading_and_bifrost_origin():
    assert "Best coding agent we can start" not in JS
    assert "Highest measured run for an enabled model" in JS
    origin = re.search(r'const BIFROST_ORIGIN = "([^"]+)"', JS).group(1)
    path = re.search(r'const BIFROST_PATH = "([^"]+)"', JS).group(1)
    assert agents.BIFROST_HARNESSES == f"{origin}{path}"
    # Written through the DOM, never through innerHTML.
    link = JS[JS.index("function renderBifrostLink"):]
    link = link[: link.index("\n}\n")]
    assert "innerHTML" not in link and "textContent" in link


def _function(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start: JS.index("\n}\n", start) + 2]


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
    script = (
        "const candidateId = (c) => `${c.key}|${c.effort}`;\n"
        + _function("sharedPickText")
        + f"\nconst roles = {json.dumps(roles)};"
        + "\nprocess.stdout.write(sharedPickText(roles, roles.worker.pick));"
    )
    text = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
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
    script = (
        "const state = { view: { patience: [{ worker: 3 }, { worker: 6 }, { worker: null }] } };\n"
        + _function("timing") + _function("nearLimit") + _function("minutesFigure") + _function("timeText")
        + f"\nprocess.stdout.write(timeText({{ speed: {{ task_seconds: {seconds}, "
        f"task_minutes: {round(seconds / 60, 1)}, task_minutes_floor_from: 'low' }} }}));"
    )
    text = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert text == expected
