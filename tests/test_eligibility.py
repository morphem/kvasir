"""EXP-01: a pick must be one the user can start, within its patience, said for the right reason.

The five planner reproductions from docs/collab/exp-01-verdict.md, the exact-seconds patience
clock, the cold-start Copilot gate and the exact throughput arithmetic. Synthetic variants:
each tuple is the Intelligence Index, cost in micro-dollars per task and time in seconds, with
both agentic components set to the index.
"""

import pytest
from test_recommend import sold

from kvasir import agents, budget, recommend
from kvasir.config import Settings


def variant(key, effort, score, cost_uusd, seconds=None):
    return {
        "model_key": key, "effort": effort, "score": score, "cost_uusd": cost_uusd,
        "output_tokens": 1000, "tokens_per_second": None, "task_seconds": seconds,
        "first_answer_seconds": None, "end_to_end_seconds": None, "thinking_seconds": None,
        "automation_bench": score, "terminal_bench": score,
        "deprecated": False, "released": "",
    }


def board(rows, cp_rows=None, disabled=None, show_all=False):
    cp_rows = sold(*{r["model_key"] for r in rows}) if cp_rows is None else cp_rows
    return recommend.build(
        rows, [], cp_rows, Settings(), [] if disabled is None else disabled,
        credit_usd=0.01, show_all=show_all,
    )


def roles(view, tier, patience):
    return view["plans"][tier][patience]["roles"]


def ident(pick):
    return None if pick is None else (pick["key"], pick["effort"])


# ---- 1. The architect's bounds apply before the worker climbs ----


def test_a_slow_architect_is_never_handed_to_the_loop_roles():
    """Heavy Fast: v2.22 gave the worker Plan · Max at 10 minutes, and the subagent card said
    no model had both agentic scores. Both loop seats stay empty, each saying why."""
    view = board([variant("plan", "max", 60, 200_000, 600), variant("loop", "max", 55, 250_000, 60)])
    fast = roles(view, "heavy", "fast")
    assert ident(fast["architect"]["pick"]) == ("plan", "max")
    assert fast["worker"]["pick"] is None
    assert fast["subagent"]["pick"] is None
    worker_why, sub_why = fast["worker"]["why"], fast["subagent"]["why"]
    assert "Loop · Max" in worker_why and "than the architect" in worker_why
    assert "3 min" in worker_why and "architect itself takes longer" in worker_why
    assert "No model on the board has been run on both agentic" not in sub_why
    assert "never delegates to itself" in sub_why
    assert "costs more per task than the architect" in sub_why
    # An incomplete base day makes no throughput claim.
    assert fast["architect"].get("extra_per_day") is None
    assert view["plans"]["heavy"]["fast"]["extra_per_day"] == {}
    assert view["plans"]["heavy"]["fast"]["base_day_complete"] is False


def test_the_architect_is_shared_only_when_it_meets_the_ceiling():
    view = board([variant("only", "max", 60, 100_000, 120)])
    for patience in ("fast", "balanced", "any"):
        seats = roles(view, "heavy", patience)
        assert ident(seats["worker"]["pick"]) == ("only", "max")
        assert seats["worker"]["same_as"] == "architect"
    view = board([variant("only", "max", 60, 100_000, 400)])
    assert roles(view, "heavy", "fast")["worker"]["pick"] is None
    assert roles(view, "heavy", "balanced")["worker"]["pick"] is None
    assert ident(roles(view, "heavy", "any")["worker"]["pick"]) == ("only", "max")


def test_the_worker_climbs_only_what_sits_under_the_architect():
    """A variant above the architect on price is out before the frontier is built, so it can
    neither be picked nor hide a cheaper rung."""
    view = board([
        variant("plan", "high", 60, 300_000, 900),
        variant("dear", "low", 58, 350_000, 60),   # quick, but dearer than the architect
        variant("fair", "low", 50, 100_000, 60),
    ])
    for patience in ("fast", "balanced"):
        assert ident(roles(view, "heavy", patience)["worker"]["pick"]) == ("fair", "low")


def test_a_board_without_agentic_scores_still_says_so():
    rows = [{**variant("m", "low", 50, 100_000, 60), "automation_bench": None, "terminal_bench": None}]
    sub = roles(board(rows), "heavy", "fast")["subagent"]
    assert sub["pick"] is None
    assert sub["why"] == "No model on the board has been run on both agentic evaluations."


# ---- 2. Exact seconds against the ceiling ----


@pytest.mark.parametrize(
    ("seconds", "fast", "balanced"),
    [(180, True, True), (180.1, False, True), (182, False, True), (360, False, True), (360.1, False, False)],
)
def test_the_ceiling_is_compared_in_seconds(seconds, fast, balanced):
    """182 seconds rounds to 3.0 minutes; v2.22 let it pass a 3-minute ceiling."""
    view = board([variant("plan", "max", 60, 400_000, 600), variant("loop", "max", 55, 250_000, seconds)])
    for patience, passes in (("fast", fast), ("balanced", balanced)):
        seats = roles(view, "heavy", patience)
        expected = ("loop", "max") if passes else None
        assert ident(seats["worker"]["pick"]) == expected, (seconds, patience)
        assert ident(seats["subagent"]["pick"]) == expected, (seconds, patience)
    candidate = next(c for c in view["candidates"] if c["key"] == "loop")
    assert candidate["speed"]["task_seconds"] == seconds
    assert candidate["speed"]["task_minutes"] == round(seconds / 60, 1)


@pytest.mark.parametrize(
    ("floor_seconds", "fast", "balanced"),
    [(180, True, True), (180.1, False, True), (360, False, True), (360.1, False, False)],
)
def test_a_lower_bound_floor_is_compared_in_seconds_too(floor_seconds, fast, balanced):
    view = board([
        variant("plan", "max", 70, 9_000_000, 900),
        variant("m", "low", 40, 100_000, floor_seconds),
        variant("m", "high", 55, 250_000),  # untimed: held to its Low's time
    ])
    high = next(c for c in view["candidates"] if (c["key"], c["effort"]) == ("m", "high"))
    assert high["speed"]["task_seconds"] == floor_seconds
    assert high["speed"]["task_minutes_floor_from"] == "low"
    for patience, passes in (("fast", fast), ("balanced", balanced)):
        assert budget.quick_enough(high, budget.PATIENCE[patience]["worker"]) is passes
        worker = roles(view, "heavy", patience)["worker"]["pick"]
        assert (ident(worker) == ("m", "high")) is passes


def test_the_quick_option_and_the_market_keep_the_floor_label():
    view = board([
        variant("plan", "max", 70, 9_000_000, 900),
        variant("m", "low", 40, 100_000, 60),
        variant("m", "medium", 45, 150_000),        # untimed, floored at Low's 60 s
        variant("m", "high", 55, 250_000, 150),
    ])
    quick = roles(view, "heavy", "fast")["worker"]["quick"]
    assert quick["label"].endswith("Medium")
    assert quick["task_minutes_floor_from"] == "low"
    assert quick["task_seconds"] == 60
    market = board(
        [variant("off", "low", 40, 100_000, 60), variant("off", "high", 55, 250_000)],
        cp_rows=sold("other"),
    )["market"]
    assert market[0]["task_minutes_floor_from"] == "low"


# ---- 3. No verdict before Copilot's model list ----


def test_no_pick_before_copilot_has_been_read():
    """v2.22 seated a disabled model as architect and worker while availability was unknown."""
    rows = [variant("fable-5.2", "max", 60, 400_000, 60), variant("open", "low", 50, 100_000, 60)]
    view = board(rows, cp_rows=[], disabled=Settings().disabled_models)
    assert view["availability_known"] is False and view["pending"] is True
    for by_patience in view["plans"].values():
        for plan in by_patience.values():
            assert plan["pending"] is True and plan["extra_per_day"] == {}
            for slot in plan["roles"].values():
                assert slot["pick"] is None
                assert "Copilot" in slot["why"]
    assert view["candidates"] == []
    reasons = {m["key"]: m["reason"] for m in view["market"]}
    assert reasons == {"fable-5.2": "not enabled for us", "open": "Copilot availability not read yet"}


def test_a_past_copilot_snapshot_still_permits_picks():
    rows = [variant("fable-5.2", "max", 60, 400_000, 60), variant("open", "low", 50, 100_000, 60)]
    view = board(rows, cp_rows=sold("fable-5.2", "open"), disabled=Settings().disabled_models)
    assert view["pending"] is False
    seats = roles(view, "heavy", "balanced")
    assert ident(seats["architect"]["pick"]) == ("open", "low")
    assert all(ident(s["pick"]) != ("fable-5.2", "max") for s in seats.values())


def test_the_full_board_still_plans_without_copilot():
    rows = [variant("open", "low", 50, 100_000, 60)]
    view = board(rows, cp_rows=[], show_all=True)
    assert ident(roles(view, "heavy", "balanced")["architect"]["pick"]) == ("open", "low")


def test_no_coding_agent_leader_before_copilot_has_been_read():
    rows = [
        {"model_key": "m", "effort": "max", "identified": True, "score": 50.0, "cost_uusd": 1_000_000,
         "harness": "codex", "harness_label": "Codex"},
    ]
    assert agents.block(rows, {}, [], None, [], 0.01)["top"] is None
    assert agents.block(rows, {}, [], None, [], 0.01, show_all=True)["top"]["key"] == "m"
    assert agents.block(rows, {}, [], {"m"}, [], 0.01)["top"]["key"] == "m"


def test_an_unknown_run_cost_never_wins_a_tie():
    priced = {"score": 50.0, "cost_uusd": 2_000_000, "harness": "a"}
    unpriced = {"score": 50.0, "cost_uusd": None, "harness": "b"}
    assert agents._best([unpriced, priced]) is priced
    assert agents._best([priced, unpriced]) is priced
    cheaper = {"score": 50.0, "cost_uusd": 1_000_000, "harness": "c"}
    assert agents._best([priced, unpriced, cheaper]) is cheaper


# ---- 4. Exact throughput and the reference by role ----


def test_spare_capacity_is_counted_from_exact_prices():
    """Cheap · Max at 10,490 micro-dollars is 1.049 credits, not 1.0: 532 extra worker tasks,
    where the rounded price claimed 558."""
    view = board([variant("cheap", "max", 60, 10_490, 60)])
    plan = view["plans"]["basic"]["fast"]
    assert plan["base_day_complete"] is True
    assert plan["extra_per_day"]["worker"] == 532
    assert plan["roles"]["worker"]["extra_per_day"] == 532
    assert plan["roles"]["worker"]["per_task_credits"] == 1.0  # display only


def test_the_reference_says_whether_the_tier_or_a_share_changed_the_pick():
    """Basic Fast: the merit-only pair costs 8,004 credits and fits 13,000, yet the architect's
    35% share cannot afford Demo · Max. The plan says which limit applied."""
    view = board([variant("demo", "max", 60, 4_000_000, 600), variant("demo", "low", 50, 200_000, 60)])
    plan = view["plans"]["basic"]["fast"]
    assert ident(plan["roles"]["architect"]["pick"]) == ("demo", "low")
    assert ident(plan["roles"]["worker"]["pick"]) == ("demo", "low")
    assert plan["reference_credits"] == 8004 and plan["reference_fits"] is True
    architect = plan["reference"]["architect"]
    assert (architect["key"], architect["effort"]) == ("demo", "max")
    assert architect["picked"] is False and architect["fits_share"] is False
    assert plan["reference"]["worker"]["picked"] is True
    assert plan["reference_limited_by"] == "share"
    # Same model, another effort: the architect's card names the one it could not afford.
    assert plan["roles"]["architect"]["out_of_reach"]["label"] == "Demo · Max"
    power = view["plans"]["power"]["fast"]
    assert power["reference_limited_by"] is None
    assert power["reference"]["architect"]["picked"] is True


def test_the_reference_says_when_the_whole_tier_is_the_limit():
    view = board([variant("demo", "max", 60, 100_000_000, 600), variant("demo", "low", 50, 200_000, 60)])
    plan = view["plans"]["basic"]["fast"]
    assert plan["reference_fits"] is False
    assert plan["reference_limited_by"] == "tier"


def test_gpt_6_3_astra_is_switched_off_by_default():
    assert "gpt-6.3-astra" in Settings().disabled_models
    view = board([variant("gpt-6.3-astra", "medium", 60, 100_000, 60)], disabled=Settings().disabled_models)
    assert view["candidates"] == []
    assert view["excluded"][0]["unavailable_reason"] == "not enabled for us"
