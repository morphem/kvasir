"""The Coding Agent Index on the page: one table, one line per role card, no change to a pick.

A row of Artificial Analysis's coding agent page is a harness + model + effort, measured as a
whole delegated run: score, cost and wall time per run. This module turns the archived rows into
what the page shows — the tab's table and lead line, and the "as a coding agent" line on each
role card — and nothing else. Phase 1 (owner, 2026-12-01): the roles are still chosen on the
Intelligence Index and the agentic score; this is context beside them.

The same invariants as the board: a row is shown only with its model and its effort, and only a
model Copilot sells and we have not switched off counts as one we can start. A card line names
the exact variant's run, or says it was not run and names the nearest measured effort of the
same model — never an estimate.
"""

from __future__ import annotations

from .naming import EFFORT_LABELS
from .naming import label as model_label
from .recommend import in_family

EFFORT_RANK = {"low": 0, "medium": 1, "high": 2, "xhigh": 3, "max": 4}

NOT_IN_COPILOT = "not in Copilot"
NOT_ENABLED = "not enabled for us"

# Bifrost's harness comparator (bifrost.blinkneuron.eu/harnesses) compares control planes in
# organisation mode. Its ids are its own: Artificial Analysis says `codex`, Bifrost `codex-cli`.
# Only pairs checked against bifrost/src/data/harness-compare.json (f48d6a3, 2026-12-13) are
# here; any other harness links to the comparator with no selection, never a guessed id.
BIFROST_HARNESSES = "https://bifrost.blinkneuron.eu/harnesses/"
BIFROST_COPILOT = "copilot-cli"
BIFROST_IDS = {
    "antigravity-cli": "antigravity-cli",
    "claude-code": "claude-code",
    "codex": "codex-cli",
    "deepseek-harness": "deepseek-harness",
    "grok-build": "cursor-agent",  # Bifrost: "Grok Build CLI (formerly Cursor Agent CLI)"
    "mistral-vibe": "mistral-vibe",
    "opencode": "opencode",
    "pi": "pi",
    "qwen-code": "qwen-code",
}


def bifrost_url(harness: str | None) -> str:
    """The comparator with Copilot CLI beside this harness, or with no selection at all."""
    other = BIFROST_IDS.get(harness or "")
    if other is None or other == BIFROST_COPILOT:
        return f"{BIFROST_HARNESSES}#mode=org"
    return f"{BIFROST_HARNESSES}#mode=org&cmp={BIFROST_COPILOT}%2C{other}"


def bifrost_id(harness: str | None) -> str | None:
    """Bifrost's id for an Artificial Analysis harness — the anchor included — or None."""
    if harness == BIFROST_COPILOT:
        return BIFROST_COPILOT
    return BIFROST_IDS.get(harness or "")


def bifrost_pair_url(left: str | None, right: str | None) -> str | None:
    """The comparator with two harnesses side by side, in this order, or None.

    Both must have a verified Bifrost id, and the two ids must differ: a self-pair would open
    Bifrost's defaults, which compare something else.
    """
    a, b = bifrost_id(left), bifrost_id(right)
    if not a or not b or a == b:
        return None
    return f"{BIFROST_HARNESSES}#mode=org&cmp={a}%2C{b}"


def _reason(key: str, sold: set[str] | None, disabled: list[str]) -> str | None:
    """Why we cannot start this model, or None when we can. None for `sold` = not known yet."""
    if sold is None:
        return None
    if key not in sold:
        return NOT_IN_COPILOT
    if any(in_family(key, family) for family in disabled):
        return NOT_ENABLED
    return None


def _view(row: dict, credit_usd: float | None) -> dict:
    """One run. `credit_usd` None is the Personal lens: dollars per run, and no credit field."""
    cost = row.get("cost_uusd")
    wall = row.get("wall_seconds")
    view = {
        "key": row["model_key"],
        "effort": row["effort"],
        "effort_label": EFFORT_LABELS.get(row["effort"], row["effort"]),
        "label": model_label(row["model_key"], row["effort"]),
        "harness": row.get("harness"),
        "harness_label": row.get("harness_label") or row.get("harness"),
        "copilot_harness": bool(row.get("copilot_harness")),
        "score": row.get("score"),
        "components": row.get("components") or {},
        "cost_uusd": cost,
        "cost_usd": None if cost is None else round(cost / 1_000_000, 4),
        "per_run_credits": None if cost is None or credit_usd is None else round(cost / 1_000_000 / credit_usd, 1),
        "wall_minutes": None if not wall else round(wall / 60, 1),
        "steps": row.get("steps"),
        "cache_hit_rate": row.get("cache_hit_rate"),
        "fallback_rate": row.get("fallback_rate"),
        "compare_url": bifrost_url(row.get("harness")),
        "bifrost_id": bifrost_id(row.get("harness")),
    }
    if credit_usd is None:
        del view["per_run_credits"]
    return view


def _named(rows: list[dict]) -> list[dict]:
    return [row for row in rows if row.get("identified") and row.get("score") is not None]


def _best(rows: list[dict]) -> dict | None:
    """The best harness for one variant: the highest score, the cheaper run on a tie.

    On a tie a known price beats an unknown one: an unpriced run is not a free run.
    """
    if not rows:
        return None
    return max(
        rows,
        key=lambda r: (r["score"], r.get("cost_uusd") is not None, -(r.get("cost_uusd") or 0)),
    )


def agent_run(rows: list[dict], key: str, effort: str, credit_usd: float | None) -> dict:
    """The card line for one pick: its own run, or the nearest measured effort of its model."""
    named = [row for row in _named(rows) if row["model_key"] == key]
    exact = _best([row for row in named if row["effort"] == effort])
    if exact:
        return {"exact": True, **_view(exact, credit_usd)}
    asked = EFFORT_RANK.get(effort)
    measured = sorted({row["effort"] for row in named if row["effort"] in EFFORT_RANK})
    if asked is None or not measured:
        return {"exact": False, "run": False, "asked_effort": effort,
                "asked_effort_label": EFFORT_LABELS.get(effort, effort)}
    # Nearest on the effort ladder; on a tie the lower effort, the cheaper and quicker run.
    nearest = min(measured, key=lambda e: (abs(EFFORT_RANK[e] - asked), EFFORT_RANK[e]))
    return {
        "exact": False,
        "run": True,
        "asked_effort": effort,
        "asked_effort_label": EFFORT_LABELS.get(effort, effort),
        **_view(_best([row for row in named if row["effort"] == nearest]), credit_usd),
    }


def annotate(plans: dict, rows: list[dict], credit_usd: float | None) -> None:
    """Give every role pick of every plan its coding agent line. Changes no pick."""
    if not rows:
        return
    for by_patience in plans.values():
        for plan in by_patience.values():
            for slot in plan["roles"].values():
                pick = slot.get("pick")
                if pick:
                    slot["agent_run"] = agent_run(rows, pick["key"], pick["effort"], credit_usd)


def _spread(rows: list[dict], reasons: dict[tuple[str, str], str | None]) -> dict | None:
    """One model at one effort in many harnesses, one of them Copilot's: how much the harness moves it."""
    by_variant: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        by_variant.setdefault((row["model_key"], row["effort"]), []).append(row)
    tested = [
        (variant, group)
        for variant, group in by_variant.items()
        if any(row.get("copilot_harness") for row in group) and len(group) > 2
    ]
    if not tested:
        return None
    # A model we can start first, then the widest comparison.
    (key, effort), group = max(
        tested, key=lambda item: (reasons.get(item[0]) is None, len(item[1]), item[0])
    )
    ranked = sorted(group, key=lambda r: -r["score"])
    copilot = next(row for row in ranked if row.get("copilot_harness"))
    return {
        "key": key,
        "effort": effort,
        "label": model_label(key, effort),
        "min": ranked[-1]["score"],
        "max": ranked[0]["score"],
        "harnesses": len(ranked),
        "best_harness": ranked[0].get("harness_label"),
        "copilot_label": copilot.get("harness_label"),
        "copilot_score": copilot["score"],
        # Joint places share a rank: 21.1 beside another 21.1 is not "behind" it.
        "copilot_rank": 1 + sum(1 for row in ranked if row["score"] > copilot["score"]),
    }


def block(
    rows: list[dict],
    meta: dict,
    versions: list[dict],
    sold: set[str] | None,
    disabled: list[str],
    credit_usd: float | None,
    show_all: bool = False,
    reason_of=None,
) -> dict | None:
    """The tab: the table (best harness per variant we can start, plus Copilot's own harness),
    the best agent we can start, the harness spread and the rows the source never identified.

    `reason_of(key, effort)` replaces the Copilot rule (the Personal lens): it returns why that
    variant cannot be started on the plans, or None. Then Copilot CLI rows get no extra place in
    the default table, and `credit_usd` is None, so no credit field is written.
    """
    if not rows:
        return None
    named = _named(rows)
    personal = reason_of is not None
    known = True if personal else sold is not None
    reasons = {
        (row["model_key"], row["effort"]): reason_of(row["model_key"], row["effort"])
        if personal
        else _reason(row["model_key"], sold, disabled)
        for row in named
    }
    best: dict[tuple[str, str], dict] = {}
    for row in named:
        variant = (row["model_key"], row["effort"])
        if best.get(variant) is None or _best([best[variant], row]) is row:
            best[variant] = row

    table = []
    default_count = 0
    for row in named:
        variant = (row["model_key"], row["effort"])
        reason = reasons[variant]
        shown = reason is None and (
            best[variant] is row or (row.get("copilot_harness") and not personal)
        )
        default_count += bool(shown)
        if not (shown or show_all):
            continue
        table.append(
            {
                **_view(row, credit_usd),
                "available": reason is None,
                "unavailable_reason": reason,
                "shown_by_default": bool(shown),
            }
        )
    table.sort(key=lambda r: (-r["score"], r["label"], r["harness_label"] or ""))

    # With no Copilot model list yet, nothing is known to be startable: the default view names
    # no leader. The full board (`show_all`) still compares every row.
    startable = [row for row in named if reasons[(row["model_key"], row["effort"])] is None]
    top = _best(startable) if (known or show_all) else None
    return {
        "benchmark_version": meta.get("benchmark_version"),
        "availability_known": known,
        "version_history": versions,
        "as_of": meta.get("as_of"),
        "captured_at": meta.get("captured_at"),
        "components": meta.get("components") or [],
        "rows": table,
        "default_count": default_count,
        "named_count": len(named),
        "top": None if top is None else _view(top, credit_usd),
        "harness_spread": _spread(named, reasons),
        "unidentified": sorted(row.get("source_name") or "?" for row in rows if not row.get("identified")),
    }
