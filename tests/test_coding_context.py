"""Coding context beside the verdict: the FrontierCode alternative and the Bifrost links.

Both are context. The alternative (EXP-01 option D) reads the worker's pick and its eligible
set, and must never move a pick in any of the nine plans. The Bifrost link uses only harness ids
checked against Bifrost's own data.
"""

import json
import pathlib

import pytest
from test_eligibility import variant
from test_recommend import sold

from kvasir import agents, budget, recommend
from kvasir.config import Settings

LABEL = "FrontierCode-AA 2.0"


def coded(key, effort, score, cost_uusd, seconds, frontiercode):
    return {**variant(key, effort, score, cost_uusd, seconds), "frontiercode": frontiercode}


def rows():
    return [
        coded("plan", "max", 70, 400_000, 600, 50.0),
        coded("work", "medium", 60, 30_000, 60, 40.0),
        coded("code", "low", 55, 25_000, 90, 48.0),
        coded("tie", "low", 52, 25_000, 60, 48.0),  # same score and price as code: key decides
        coded("dear", "high", 58, 35_000, 60, 60.0),  # codes better, costs more than the worker
        coded("slow", "high", 50, 20_000, 400, 70.0),  # codes best, too slow for Fast and Balanced
    ]


def build(data, label=LABEL, disabled=None):
    return recommend.build(
        data, [], sold(*{r["model_key"] for r in data}), Settings(),
        [] if disabled is None else disabled, credit_usd=0.01, frontiercode_label=label,
    )


def ident(pick):
    return None if pick is None else (pick["key"], pick["effort"])


def test_the_alternative_codes_better_for_no_more_money_inside_the_workers_bounds():
    view = build(rows())
    fast = view["plans"]["heavy"]["fast"]["roles"]["worker"]
    assert ident(fast["pick"]) == ("work", "medium")
    alt = fast["coding_alternative"]
    assert alt["status"] == "found" and alt["version"] == LABEL
    # Not dear (costs more), not slow (over 3 min), and code over tie on the key.
    assert ident(alt["alternative"]) == ("code", "low")
    assert alt["alternative"]["frontiercode"] == 48.0 and alt["pick"]["frontiercode"] == 40.0
    assert alt["alternative"]["per_task_credits"] == 2.5 and alt["pick"]["per_task_credits"] == 3.0
    assert alt["faster"] is False  # 90 s against 60 s, both measured

    # At Any pace the worker climbs to the architect's own variant; slow is now eligible.
    anyway = view["plans"]["heavy"]["any"]["roles"]["worker"]
    assert ident(anyway["pick"]) == ("plan", "max")
    assert ident(anyway["coding_alternative"]["alternative"]) == ("slow", "high")
    assert anyway["coding_alternative"]["faster"] is True


def test_no_alternative_when_nothing_eligible_codes_better():
    data = [r for r in rows() if r["model_key"] in {"plan", "work"}]
    alt = build(data)["plans"]["heavy"]["fast"]["roles"]["worker"]["coding_alternative"]
    assert alt["status"] == "none" and "alternative" not in alt


def test_a_disabled_model_is_never_the_alternative():
    view = build(rows(), disabled=["code"])
    alt = view["plans"]["heavy"]["fast"]["roles"]["worker"]["coding_alternative"]
    assert ident(alt["alternative"]) == ("tie", "low")


@pytest.mark.parametrize("label", [None, "", "FrontierCode-AA"])
def test_the_comparison_is_suppressed_without_a_version(label):
    alt = build(rows(), label=label)["plans"]["heavy"]["fast"]["roles"]["worker"]["coding_alternative"]
    assert alt["status"] == "unversioned" and "alternative" not in alt


def test_the_comparison_is_suppressed_when_the_pick_has_no_score():
    data = [{**r, "frontiercode": None} if r["model_key"] == "work" else r for r in rows()]
    alt = build(data)["plans"]["heavy"]["fast"]["roles"]["worker"]["coding_alternative"]
    assert alt["status"] == "unscored" and "alternative" not in alt


def test_faster_is_never_claimed_from_a_lower_bound():
    def candidate(key, seconds, floor_from=None, frontiercode=40.0, cost=30_000):
        return {
            "key": key, "effort": "high", "label": f"{key} · High", "effort_label": "High",
            "score": 50, "cost_uusd": cost, "frontiercode": frontiercode,
            "speed": {"task_seconds": seconds, "task_minutes": round(seconds / 60, 1),
                      "task_minutes_floor_from": floor_from},
        }

    pick = candidate("pick", 120)
    other = candidate("other", 60, floor_from="medium", frontiercode=45.0, cost=20_000)
    alt = budget.coding_alternative(pick, [pick, other], None, 3.0, 1_000.0, 0.01)
    assert ident(alt["alternative"]) == ("other", "high")
    assert alt["faster"] is None
    assert alt["alternative"]["task_minutes_floor_from"] == "medium"


def picks(view):
    return {
        (tier, patience, role): ident(slot["pick"])
        for tier, by_patience in view["plans"].items()
        for patience, plan in by_patience.items()
        for role, slot in plan["roles"].items()
    }


def without_context(view):
    plans = json.loads(json.dumps(view["plans"]))
    for by_patience in plans.values():
        for plan in by_patience.values():
            for slot in plan["roles"].values():
                slot.pop("coding_alternative", None)
                if slot.get("pick"):
                    slot["pick"].pop("frontiercode", None)
    return plans


@pytest.mark.parametrize(
    "rewrite",
    [
        lambda r: None,  # never scored
        lambda r: 100.0 - r["score"],  # the inverse of the Intelligence Index
        lambda r: 99.0,  # a tie everywhere
    ],
)
def test_coding_scores_never_change_any_of_the_nine_plans(rewrite):
    baseline = build(rows())
    changed = build([{**r, "frontiercode": rewrite(r)} for r in rows()])
    assert len(picks(baseline)) == 27
    assert picks(changed) == picks(baseline)
    assert without_context(changed) == without_context(baseline)


# ---- Bifrost harness comparator ----

BIFROST_DATA = pathlib.Path(__file__).parents[2] / "bifrost" / "src" / "data" / "harness-compare.json"


def test_bifrost_links_pair_copilot_cli_with_a_verified_harness():
    assert agents.bifrost_url("codex") == (
        "https://bifrost.blinkneuron.eu/harnesses/#mode=org&cmp=copilot-cli%2Ccodex-cli"
    )
    assert agents.bifrost_url("claude-code").endswith("&cmp=copilot-cli%2Cclaude-code")
    assert agents.bifrost_url("grok-build").endswith("&cmp=copilot-cli%2Ccursor-agent")
    # Copilot CLI itself, an unmapped harness and a missing one: the comparator, no selection.
    for harness in ("copilot-cli", "muse-code", "devin-cli", None, ""):
        assert agents.bifrost_url(harness) == "https://bifrost.blinkneuron.eu/harnesses/#mode=org"
    for harness, other in agents.BIFROST_IDS.items():
        url = agents.bifrost_url(harness)
        assert url.startswith("https://bifrost.blinkneuron.eu/harnesses/#mode=org&cmp=copilot-cli%2C")
        assert other != agents.BIFROST_COPILOT


@pytest.mark.skipif(not BIFROST_DATA.exists(), reason="no adjacent bifrost checkout")
def test_every_mapped_bifrost_id_exists_in_bifrost():
    data = json.loads(BIFROST_DATA.read_text(encoding="utf-8"))
    ids = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("id"), str):
                ids.add(node["id"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    assert agents.BIFROST_COPILOT in ids
    assert set(agents.BIFROST_IDS.values()) <= ids


def test_every_agent_row_carries_its_comparator_link():
    row = {
        "model_key": "gpt-6", "effort": "high", "harness": "codex", "harness_label": "Codex",
        "identified": True, "score": 50.0, "cost_uusd": 1_000_000, "wall_seconds": 600,
    }
    view = agents._view(row, 0.01)
    assert view["compare_url"].endswith("cmp=copilot-cli%2Ccodex-cli")


def test_a_harness_pair_needs_two_distinct_verified_ids_in_selection_order():
    base = "https://bifrost.blinkneuron.eu/harnesses/"
    assert agents.bifrost_pair_url("claude-code", "codex") == f"{base}#mode=org&cmp=claude-code%2Ccodex-cli"
    assert agents.bifrost_pair_url("codex", "claude-code") == f"{base}#mode=org&cmp=codex-cli%2Cclaude-code"
    assert agents.bifrost_pair_url("copilot-cli", "grok-build") == f"{base}#mode=org&cmp=copilot-cli%2Ccursor-agent"
    for left, right in (("codex", "codex"), ("codex", "devin-cli"), (None, "codex"), ("muse-code", "pi"), ("", "")):
        assert agents.bifrost_pair_url(left, right) is None, (left, right)
    assert agents.bifrost_id("copilot-cli") == agents.BIFROST_COPILOT
    assert agents.bifrost_id("codex") == "codex-cli" and agents.bifrost_id("devin-cli") is None


def test_an_agent_row_carries_its_bifrost_id_or_none():
    row = {"model_key": "gpt-6", "effort": "high", "identified": True, "score": 50.0}
    assert agents._view({**row, "harness": "codex"}, 0.01)["bifrost_id"] == "codex-cli"
    assert agents._view({**row, "harness": "zcode"}, 0.01)["bifrost_id"] is None
