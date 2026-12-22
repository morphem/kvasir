"""The Personal lens: which agent to start on three $20 subscriptions, today.

ChatGPT Plus · Codex CLI, Claude Pro · Claude Code and paid Google AI Pro · Antigravity CLI. The
lens reads the same Artificial Analysis board as the organisation's verdict, before any Copilot
filter, and replaces "sold by Copilot and not switched off" with "included on one of the three
plans, at an effort its client documents".

Option C (EXP-02 §3): the organisation's value rules without a budget. There is no tier, no
credit conversion, no base day and no spare: the fees are not a shared allowance, nothing
measures what is left of one, and AA's dollars per task predict no subscription's quota. The
architect takes the highest Intelligence Index; the worker and the subagent climb the same
frontiers at the same $0.75 a point, under the same patience ceilings. A reader can pause a plan
for the session; its routes leave the pool before anything is computed.

Every candidate gets one of five statuses, and only the first can hold a role:

    included      the plan includes the model, and its client documents this effort
    check_effort  the plan includes the model, but no public statement covers this effort
    extra_charge  the plan bills the model separately (Fable on Claude Pro)
    unavailable   none of the three plans offers the model
    unknown       the plan's evidence is not verified: no successful check in GRACE_HOURS

AA-deprecated models stay eligible when an active plan still includes them (matching
Organisation Copilot, where AA archives a previous generation while the provider still offers
it); non-included deprecated models keep the reason "deprecated on AA". A plan read never, or
not for GRACE_HOURS, is *unknown*, never "removed": a failed read says nothing about the plan.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import budget
from .collectors import PLAN_MODULES
from .naming import vendor_of
from .recommend import _version_coding_alternative, gaps, in_family, merge, value_ladder

GRACE_HOURS = 48

PLANS = [
    {
        "id": module.PLAN,
        "source": module.SOURCE,
        "name": name,
        "client": module.CLIENT,
        "label": module.LABEL,
        "vendor": vendor,
        "url": module.SITE_URL,
    }
    for module, name, vendor in zip(
        PLAN_MODULES,
        ("ChatGPT Plus", "Claude Pro", "Paid Google AI Pro"),
        ("openai", "anthropic", "google"),
    )
]
PLAN_IDS = tuple(plan["id"] for plan in PLANS)
PLAN_BY_VENDOR = {plan["vendor"]: plan for plan in PLANS}

STATUSES = ("included", "check_effort", "extra_charge", "unavailable", "unknown")
STATUS_LABELS = {
    "included": "Included",
    "check_effort": "Check effort",
    "extra_charge": "Extra charge",
    "unavailable": "Unavailable",
    "unknown": "Unknown",
}
DEPRECATED = "deprecated on AA"

# The Bifrost comparator with the three plans and their native clients, checked against
# bifrost/src/data/harness-compare.json; `parseBifrost` in web/js/links.js validates it again.
BIFROST_PERSONAL = (
    "https://bifrost.blinkneuron.eu/harnesses/#mode=ind"
    "&providers=chatgpt-plan%2Cclaude-plan%2Cgoogle-ai-plan&sanctioned=1"
    "&cmp=codex-cli%2Cclaude-code%2Cantigravity-cli"
)


def _time(value: str | None) -> datetime | None:
    if not value:
        return None
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def plan_states(readings: dict[str, tuple[list[dict], dict, dict]], now: datetime | None = None) -> list[dict]:
    """Each plan's evidence and whether it may be used. Pure.

    `readings` maps a plan source to (rows, meta, run status). The evidence holds for
    GRACE_HOURS after the last *successful* check — not after the snapshot's capture, which an
    unchanged reading never moves. Within it a failing source is amber (`grace`), still used;
    after it, or never read, the plan is `unknown` and none of its routes is planned.
    """
    now = now or datetime.now(timezone.utc)
    out = []
    for plan in PLANS:
        rows, meta, entry = readings.get(plan["source"], ([], {}, {}))
        success = _time(entry.get("last_success"))
        fresh = bool(rows) and success is not None and now - success <= timedelta(hours=GRACE_HOURS)
        if not fresh:
            state = "unknown"
        elif entry.get("failing"):
            state = "grace"
        else:
            state = "verified"
        counted = [row for row in rows if not row.get("family")]
        out.append(
            {
                **plan,
                "state": state,
                "rows": rows if fresh else [],
                "meta": meta,
                "last_success": entry.get("last_success"),
                "last_run": entry.get("last_run"),
                "failing": bool(entry.get("failing")),
                "captured_at": meta.get("captured_at"),
                "expires_at": (success + timedelta(hours=GRACE_HOURS)).isoformat(timespec="seconds")
                if success
                else None,
                "documents": meta.get("documents") or [plan["url"]],
                "counts": {
                    status: sum(1 for row in counted if row["status"] == status)
                    for status in ("included", "extra_charge", "unavailable", "unknown", "context")
                },
            }
        )
    return out


def _plan_row(rows: list[dict], key: str) -> dict | None:
    """The plan's statement about this model: its own row first, then a family row."""
    exact = next((row for row in rows if not row.get("family") and row["model_key"] == key), None)
    if exact is not None:
        return exact
    return next((row for row in rows if row.get("family") and in_family(key, row["model_key"])), None)


def classify(candidate: dict, states: dict[str, dict], paused: frozenset[str] = frozenset()) -> dict:
    """One variant's Personal status, and why. Only the maker's own plan is a route (EXP-02 §1)."""
    key, effort = candidate["key"], candidate["effort"]
    plan = PLAN_BY_VENDOR.get(candidate.get("vendor") or vendor_of(key))
    out = {
        "status": "unavailable",
        "plan": None,
        "plan_label": None,
        "reason": "not on any of the three plans",
        "efforts": [],
        "conditions": "",
        "deprecated": bool(candidate.get("deprecated")),
        "paused": False,
        "eligible": False,
    }
    if plan is None:
        return out
    state = states[plan["id"]]
    out.update(plan=plan["id"], plan_label=plan["label"], paused=plan["id"] in paused)
    if state["state"] == "unknown":
        out.update(status="unknown", reason=f"{plan['name']} not verified in the last {GRACE_HOURS} h")
        return out
    row = _plan_row(state["rows"], key)
    if row is None or row["status"] in ("unavailable", "context"):
        out["reason"] = f"not on {plan['name']}"
        return out
    out.update(efforts=row.get("efforts") or [], conditions=row.get("conditions") or "")
    if row["status"] == "extra_charge":
        out.update(status="extra_charge", reason=f"billed extra on {plan['name']}")
    elif row["status"] == "unknown":
        out.update(status="unknown", reason=f"no statement about {plan['name']}")
    elif effort in out["efforts"]:
        out.update(status="included", reason=None)
    else:
        out.update(
            status="check_effort",
            reason=f"{plan['client']} documents no {effort} effort for it",
        )
    if out["paused"] and out["status"] == "included":
        out["reason"] = f"{plan['name']} paused"
    elif out["deprecated"] and out["status"] != "included":
        out["reason"] = DEPRECATED if out["reason"] is None else f"{out['reason']}; {DEPRECATED}"
    out["eligible"] = out["status"] == "included" and not out["paused"]
    return out


def confirmed_keys(rows_by_source: dict[str, list[dict]]) -> set[str]:
    """Models a plan includes, by exact key — the AA collector recovers these off-board too."""
    return {
        row["model_key"]
        for rows in rows_by_source.values()
        for row in rows
        if row.get("status") == "included" and not row.get("family")
    }


# ---------- the roles ----------


def _price(candidate: dict) -> str:
    return f"${candidate['cost_uusd'] / 1_000_000:.2f} per AA index task"


def _blocked(speed_blocked: dict | None, ceiling: float | None) -> str:
    if not speed_blocked:
        return ""
    if speed_blocked["task_minutes"] is None:
        return (
            f" Not {speed_blocked['label']} ({speed_blocked['score']:.1f}): not timed, so nothing says "
            f"it stays within the {ceiling:g} min this patience allows."
        )
    return (
        f" Not {speed_blocked['label']} ({speed_blocked['score']:.1f}): {speed_blocked['task_minutes']:g} "
        f"min a task, over the {ceiling:g} min this patience allows."
    )


def _empty(pool: list[dict], role: str, ceiling: float | None, architect: dict | None) -> str:
    if not pool:
        return (
            "No included, priced variant on the active plans: every route is paused, unverified, "
            "billed extra or at an effort its client does not document."
        )
    if role == "subagent":
        if not any(budget.agentic_score(c) is not None for c in pool):
            return "No included variant has been run on both agentic evaluations."
        return (
            "No included variant with both agentic scores is cheaper than the architect, distinct "
            f"from it and within the {ceiling:g} min this patience allows."
        )
    quick = [c for c in pool if budget.quick_enough(c, ceiling)]
    if not quick:
        return (
            f"No included variant finishes a task within the {ceiling:g} min this patience allows, "
            "or nobody timed it."
        )
    return (
        f"Within the {ceiling:g} min this patience allows, every included variant scores or costs "
        f"more per task than the architect ({architect['label']})."
    )


def _quick(pick: dict, pool: list[dict]) -> dict | None:
    quick = budget.quick_option(pick, pool)
    if quick is None:
        return None
    return {
        "label": quick["label"],
        "effort_label": quick["effort_label"],
        "score": quick["score"],
        "task_minutes": budget.loop_minutes(quick),
        "task_seconds": budget.loop_seconds(quick),
        "task_minutes_floor_from": (quick.get("speed") or {}).get("task_minutes_floor_from"),
        "cost_usd": quick["cost_usd"],
    }


def plan_for_patience(pool: list[dict], patience_id: str, frontiercode_label: str | None = None) -> dict:
    """The three roles at one patience, on the eligible pool. No tier, no share, no credits."""
    ceiling = budget.PATIENCE[patience_id]["worker"]
    roles: dict[str, dict] = {}

    architect = min(pool, key=lambda c: (-c["score"], c["cost_uusd"], c["key"], c["effort"]), default=None)
    if architect is None:
        roles["architect"] = {"pick": None, "ceiling_minutes": None, "why": _empty(pool, "architect", None, None)}
    else:
        roles["architect"] = {
            "pick": architect,
            "why": f"Highest Intelligence Index on the included routes: {_price(architect)}. No time "
            "limit — a plan is made once.",
            "ceiling_minutes": None,
            "speed_blocked": None,
        }

    # The worker: the organisation's ladder walk, without the share — bounded by the architect
    # and by patience before the frontier is built.
    bounded = [c for c in pool if architect is None or budget._below(architect, c)]
    rungs = budget._loop_pool(bounded, ceiling)
    worker = budget._climb(rungs, budget.FAIR_USD_PER_PP)
    ignored = [
        c
        for c in budget.frontier(pool)
        if not budget.quick_enough(c, ceiling)
        and (worker is None or c["score"] > worker["score"])
        and (architect is None or budget._below(architect, c))
        and budget._variant(c) != budget._variant(architect)
    ]
    best = max(ignored, key=lambda c: c["score"], default=None)
    blocked = (
        {"label": best["label"], "score": best["score"], "task_minutes": budget.loop_minutes(best)}
        if best
        else None
    )
    if worker is None:
        roles["worker"] = {
            "pick": None,
            "ceiling_minutes": ceiling,
            "speed_blocked": blocked,
            "why": _empty(pool, "worker", ceiling, architect),
        }
    else:
        roles["worker"] = {
            "pick": worker,
            "why": f"Climbs while a point costs at most ${budget.FAIR_USD_PER_PP:.2f}. Lands at "
            f"{_price(worker)}." + _blocked(blocked, ceiling),
            "ceiling_minutes": ceiling,
            "speed_blocked": blocked,
        }
        if architect is not None and budget._variant(worker) == budget._variant(architect):
            roles["worker"]["same_as"] = "architect"
        quick = _quick(worker, pool)
        if quick:
            roles["worker"]["quick"] = quick
        roles["worker"]["coding_alternative"] = budget.coding_alternative(
            worker, pool, architect, ceiling, None, None
        )
        _version_coding_alternative(roles["worker"], frontiercode_label)

    bar = budget.subagent_bar(pool)
    sub, under, sub_blocked = budget._subagent(pool, ceiling, bar, architect)
    if sub is None:
        roles["subagent"] = {
            "pick": None,
            "ceiling_minutes": ceiling,
            "why": _empty(pool, "subagent", ceiling, architect),
        }
    else:
        if under:
            base = (
                f"Nothing at {bar['share']:.0%} of the agentic leader ({bar['score']:.1f}) fits this "
                f"patience — the best agentic score that does. {_price(sub)}."
            )
        else:
            base = (
                f"From {bar['share']:.0%} of the agentic leader ({bar['score']:.1f}), climbs while an "
                f"agentic point costs at most ${budget.FAIR_USD_PER_PP:.2f}. Lands at {_price(sub)}."
            )
        roles["subagent"] = {
            "pick": sub,
            "agentic_score": budget.agentic_score(sub),
            "why": base + _blocked(sub_blocked, ceiling),
            "speed_blocked": sub_blocked,
            "ceiling_minutes": ceiling,
            "bar": bar,
            "under_bar": under,
        }

    picks = {role: slot for role, slot in roles.items() if slot.get("pick")}
    return {"patience": patience_id, "pending": False, "roles": roles, "gaps": gaps(picks)}


def build(
    aa_rows: list[dict],
    states: list[dict],
    paused: frozenset[str] = frozenset(),
    show_all: bool = False,
    frontiercode_label: str | None = None,
) -> dict:
    """The Personal payload's board and plans. Never touches Copilot data or the verdict log."""
    candidates, _ = merge(aa_rows, [], [])
    by_id = {state["id"]: state for state in states}
    for candidate in candidates:
        personal = classify(candidate, by_id, paused)
        candidate["personal"] = personal
        candidate["availability"] = personal["status"]
        candidate["available"] = personal["eligible"]
        candidate["unavailable_reason"] = None if personal["eligible"] else (
            personal["reason"] or STATUS_LABELS[personal["status"]]
        )

    related = [c for c in candidates if c["personal"]["plan"] is not None]
    if show_all:
        visible = [c for c in candidates if c["available"] or not c["deprecated"]]
        excluded = []
    else:
        visible = [c for c in candidates if c["available"]]
        excluded = [c for c in related if not c["available"]]
    pool = [c for c in visible if c["available"] and c["priced"]]
    shown = {c["key"] for c in visible}
    market: dict[str, dict] = {}
    for c in candidates:
        if c["key"] in shown or c["deprecated"] or not c["priced"]:
            continue
        if c["key"] not in market or c["score"] > market[c["key"]]["score"]:
            market[c["key"]] = c

    plans = {pid: plan_for_patience(pool, pid, frontiercode_label) for pid in budget.PATIENCE}
    status_counts = {
        plan["id"]: {
            status: sum(1 for c in related if c["personal"]["plan"] == plan["id"] and c["personal"]["status"] == status)
            for status in STATUSES
        }
        for plan in PLANS
    }
    return {
        "lens": "personal",
        "plans_by_patience": plans,
        "subscriptions": [
            {
                key: state[key]
                for key in (
                    "id", "name", "client", "label", "url", "state", "last_success", "last_run",
                    "failing", "captured_at", "expires_at", "documents", "counts",
                )
            }
            | {
                "paused": state["id"] in paused,
                "variants": status_counts[state["id"]],
                "effort_extract": (state["meta"] or {}).get("effort_extract"),
                "default_model": (state["meta"] or {}).get("default_model"),
                "rows": [
                    {k: row.get(k) for k in ("model_key", "status", "efforts", "family", "source_name", "conditions", "section")}
                    for row in state["rows"]
                ],
            }
            for state in states
        ],
        "paused": sorted(paused),
        "grace_hours": GRACE_HOURS,
        "statuses": STATUS_LABELS,
        "bifrost_url": BIFROST_PERSONAL,
        "ladder": value_ladder([c for c in visible if c["priced"]]),
        "candidates": sorted(visible, key=lambda c: -c["score"]),
        "unpriced": sorted(
            ({"key": c["key"], "label": c["label"], "released": c["released"]} for c in visible if not c["priced"]),
            key=lambda c: c["label"],
        ),
        "excluded": sorted(excluded, key=lambda c: -c["score"]),
        "market": [
            {
                "key": c["key"], "label": c["label"], "score": c["score"],
                "cost_usd": c["cost_usd"], "output_tokens": c["output_tokens"],
                "task_minutes": (c["speed"] or {}).get("task_minutes"),
                "task_minutes_floor_from": (c["speed"] or {}).get("task_minutes_floor_from"),
                "reason": c["unavailable_reason"],
            }
            for c in sorted(market.values(), key=lambda c: -c["score"])
        ],
        "all_candidates_count": len(candidates),
        "eligible_count": len(pool),
        "pending": False,
        "thresholds": {
            "bargain_usd_per_pp": budget.BARGAIN_USD_PER_PP,
            "fair_usd_per_pp": budget.FAIR_USD_PER_PP,
            "subagent_bar": budget.SUBAGENT_BAR,
        },
        "assumptions": {
            "fair_usd_per_pp": budget.FAIR_USD_PER_PP,
            "bargain_usd_per_pp": budget.BARGAIN_USD_PER_PP,
            "subagent_bar": budget.SUBAGENT_BAR,
            "quick_share": budget.QUICK_SHARE,
            "patience": budget.PATIENCE,
            "default_patience": budget.DEFAULT_PATIENCE,
        },
    }


def reason_for(states: list[dict], paused: frozenset[str]):
    """`agents.block`'s eligibility rule in this lens: why (key, effort) cannot be started."""
    by_id = {state["id"]: state for state in states}

    def reason(key: str, effort: str) -> str | None:
        found = classify({"key": key, "effort": effort, "vendor": vendor_of(key)}, by_id, paused)
        return None if found["eligible"] else (found["reason"] or STATUS_LABELS[found["status"]])

    return reason


__all__ = ["GRACE_HOURS", "PLANS", "PLAN_IDS", "build", "classify", "confirmed_keys", "plan_states", "reason_for"]
