"""Artificial Analysis Coding Agent Index — a model inside a coding agent, working a task alone.

The Intelligence Index runs a model in Artificial Analysis's own harness. This page runs it
inside real coding agents (Codex, Claude Code, Antigravity CLI, Copilot CLI, ...) on three
agentic evaluations, and publishes one row per harness + model + effort: the index score, the
three component scores, cost and wall time per run, steps, tokens and safety counts, all from
the same runs. It is context for the role cards, never a score a role is chosen on.

The RSC stream held the full table in `benchmarkRows` on 2026-12-01. Since 2026-12-08,
`comparisons` also contains rows for each model tested across harnesses. Merge the two
tables by ID, with priority for `benchmarkRows`. The top-level `rows` holds headline cards.
The server-rendered HTML supplies the index version ("Coding Agent Index v2.1").

Identity is by rule, never by display name: `model_key(model.release.shortName)` plus
`model.effort.slug`. A row with no model, a router (two models in one row) or a reasoning row
with no effort has no single model at a named effort: it is archived with `identified: false`
and never shown with numbers. Use `agentSlug` for the harness, or `harnessSlug` if it is empty.

The stream is the site's implementation detail, not an API, so the parser refuses a half-read
page. Each row must resolve to an ID. Each identified run must name its harness. Component
versions must agree across rows. The page must have an index version, MIN_ROWS distinct rows
and MIN_NAMED identified runs with a score, cost and wall time. If a check fails, the page
keeps the last good reading.
"""

from __future__ import annotations

import json
import os
import re

from ..htmlparse import usd_to_uusd
from ..naming import model_key, vendor_of
from .artificialanalysis import _dict, _effort, _payload, _text

SOURCE = "aa-agents"
URL = os.environ.get(
    "KVASIR_AA_AGENTS_URL", "https://artificialanalysis.ai/agents/coding-agents"
)
SITE_URL = "https://artificialanalysis.ai/agents/coding-agents"
METHOD_URL = "https://artificialanalysis.ai/methodology/coding-agents-benchmarking"
LABEL = "AA Coding Agent Index"

MIN_ROWS = 50
MIN_NAMED = 40

_ROWS_KEY = '"benchmarkRows":['
_COMPARISONS_KEY = '"comparisons":['
_VERSION = re.compile(r"Coding Agent Index v(\d+(?:\.\d+)*)")
# "frontiercode-v2.0" -> "frontiercode", "terminal-bench-v4" -> "terminal_bench": a component
# keeps its key across its own version bumps; the version is in meta.
_COMPONENT_VERSION = re.compile(r"-v\d+(?:\.\d+)*$")
# The harness maker that sells it: a row run in GitHub's own harness is a setup Copilot users
# can run as it is.
COPILOT_CREATOR = "github"


def component_key(dataset_index_name: str) -> str:
    return _COMPONENT_VERSION.sub("", dataset_index_name or "").replace("-", "_")


def _num(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _pct(value: float | None) -> float | None:
    return None if value is None else round(value * 100, 1)


def _share(part, whole) -> float | None:
    part, whole = _num(part), _num(whole)
    return round(part / whole, 4) if part is not None and whole else None


def _evals(entry: dict) -> list[dict]:
    evals = entry.get("evals")
    return [e for e in evals if isinstance(e, dict)] if isinstance(evals, list) else []


def _components(entry: dict) -> list[str]:
    # Compare the source names before component_key removes their version suffixes.
    return sorted(e.get("datasetIndexName") or "" for e in _evals(entry))


def _identity(entry: dict) -> tuple[str, str] | None:
    """(model key, effort) when the row names one model at one effort, otherwise None."""
    model = entry.get("model")
    if not isinstance(model, dict) or entry.get("isRouter") is True:
        return None
    name = _dict(model.get("release")).get("shortName")
    effort = _effort(model)
    name = _text(name)
    if not name or effort == "default":
        return None
    return model_key(name), effort


def _row(entry: dict) -> dict:
    identity = _identity(entry)
    mean = _dict(entry.get("mean"))
    safety = _dict(entry.get("safety"))
    cost = None if entry.get("isUnavailable") is True else _num(mean.get("costUsd"))
    wall = _num(mean.get("agentWallTimeSec"))
    steps = _num(mean.get("steps"))
    key, effort = identity or ("", "default")
    return {
        "model_key": key,
        "effort": effort,
        "identified": identity is not None,
        "vendor": vendor_of(key) if key else "",
        "source_id": entry.get("id"),
        "source_name": _text(entry.get("displayLabel")),
        "harness": _text(entry.get("agentSlug")) or _text(entry.get("harnessSlug")),
        "harness_name": _text(entry.get("agentName")),
        "copilot_harness": _dict(entry.get("agentCreator")).get("slug") == COPILOT_CREATOR,
        "unavailable": entry.get("isUnavailable") is True,
        "score": _pct(_num(entry.get("indexScore"))),
        "cost_uusd": usd_to_uusd(cost) if cost is not None else None,
        "components": {
            component_key(e.get("datasetIndexName", "")): _pct(_num(_dict(e.get("mean")).get("reward")))
            for e in _evals(entry)
        },
        "wall_seconds": round(wall, 1) if wall is not None else None,
        "steps": round(steps) if steps is not None else None,
        "tokens_in": _int(mean.get("inputTokens")),
        "tokens_out": _int(mean.get("outputTokens")),
        "tokens_cached": _int(mean.get("cacheTokens")),
        "tokens_total": _int(mean.get("totalTokens")),
        "cache_hit_rate": _round(_num(mean.get("cacheHitRate")), 3),
        "refusal_rate": _round(_num(safety.get("rate")), 4),
        "fallback_rate": _share(safety.get("fallbackAttemptCount"), safety.get("attemptCount")),
        "reward_hacking": {
            component_key(e.get("datasetIndexName", "")): _round(
                _num(_dict(e.get("rewardHacking")).get("rate")), 4
            )
            for e in _evals(entry)
        },
    }


def _int(value) -> int | None:
    number = _num(value)
    return round(number) if number is not None else None


def _round(value: float | None, places: int) -> float | None:
    return None if value is None else round(value, places)


def _as_of(table: list[dict]) -> str:
    stamps = [
        _dict(e.get("rewardHacking")).get("materializedAt") or ""
        for entry in table
        for e in _evals(entry)
    ]
    return max(stamps, default="")


def _resolve(stream: str, value):
    """Follow an RSC reference such as "$67:props:children:props:rows:0" to its value.

    The rows the page also shows as headline cards are sent once, in the cards' element, and the
    table refers to them by path: eight of the 68 rows on 2026-12-01. "props" is the fourth item
    of an element array ["$", type, key, props]. Anything that is not a reference comes back as
    it is. An unresolved reference returns None so the parser can refuse the reading.
    """
    if not (isinstance(value, str) and re.fullmatch(r"\$[0-9a-f]+(?::[^:]+)+", value)):
        return value
    target, *path = value[1:].split(":")
    found = re.search(rf"(?:^|\n){target}:", stream)
    if not found:
        return None
    try:
        node, _ = json.JSONDecoder().raw_decode(stream, found.end())
    except json.JSONDecodeError:
        return None
    for step in path:
        if isinstance(node, list) and step == "props" and len(node) == 4 and node[0] == "$":
            node = node[3]
        elif isinstance(node, list) and step.isdigit() and int(step) < len(node):
            node = node[int(step)]
        elif isinstance(node, dict) and step in node:
            node = node[step]
        else:
            return None
    return node


def parse(raw: str) -> tuple[list[dict], dict]:
    version = _VERSION.search(raw)
    if not version:
        raise ValueError("aa-agents: no Coding Agent Index version on the page — refused")

    stream = _payload(raw)
    start = stream.find(_ROWS_KEY)
    if start < 0:
        raise ValueError("aa-agents: read 0 rows — page shape changed")
    decoder = json.JSONDecoder()
    entries, _ = decoder.raw_decode(stream, start + len(_ROWS_KEY) - 1)
    start = stream.find(_COMPARISONS_KEY)
    if start >= 0:
        comparisons, _ = decoder.raw_decode(stream, start + len(_COMPARISONS_KEY) - 1)
        for comparison in comparisons:
            entries.extend(comparison["rows"])

    by_id = {}
    for position, entry in enumerate(entries, start=1):
        row = _resolve(stream, entry)
        if not isinstance(row, dict) or not row.get("id"):
            raise ValueError(f"aa-agents: cannot read the ID of row {position}")
        by_id.setdefault(row["id"], row)
    table = list(by_id.values())
    if len(table) < MIN_ROWS:
        raise ValueError(f"aa-agents: read {len(table)} rows — page shape changed")

    expected = _components(table[0])
    if len(expected) != 3 or not all(expected) or len(set(map(component_key, expected))) != 3:
        raise ValueError(f"aa-agents: first row has components {expected} — page shape changed")
    for entry in table:
        if _components(entry) != expected:
            raise ValueError(
                f"aa-agents: {entry.get('displayLabel')} has components {_components(entry)}, "
                f"not {expected} — page shape changed"
            )

    rows = [_row(entry) for entry in table]
    named = 0
    for row in rows:
        if not row["identified"]:
            continue
        if not row["harness"]:
            raise ValueError(f"aa-agents: no harness for row {row['source_id']}")
        if all(row[k] is not None for k in ("score", "cost_uusd", "wall_seconds")):
            named += 1
    if named < MIN_NAMED:
        raise ValueError(f"aa-agents: {named} named rows with harness, score, cost and time")

    # Each harness slug under one name, whichever spelling the site used on which row.
    names: dict[str, set[str]] = {}
    for row in rows:
        if row["harness"] and row["harness_name"]:
            names.setdefault(row["harness"], set()).add(row["harness_name"])
    harnesses = {slug: min(spellings, key=lambda n: (len(n), n)) for slug, spellings in names.items()}
    for row in rows:
        row["harness_label"] = harnesses.get(row["harness"], row["harness"])

    first = table[0]
    return rows, {
        "benchmark_version": version.group(1),
        "components": [
            {
                "key": component_key(e.get("datasetIndexName", "")),
                "name": e.get("evaluationDatasetSlug") or e.get("datasetIndexName"),
                "dataset": e.get("refDatasetName") or "",
            }
            for e in sorted(_evals(first), key=lambda e: component_key(e.get("datasetIndexName", "")))
        ],
        "row_count": len(rows),
        "named_count": named,
        "as_of": _as_of(table),
    }


async def fetch(client) -> tuple[list[dict], dict]:
    from ..failures import stage

    with stage("agents_page"):
        response = await client.get(URL, follow_redirects=True)
        response.raise_for_status()
        return parse(response.text)
