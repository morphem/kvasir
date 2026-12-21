"""Paid Google AI Pro · Antigravity CLI — which models the plan includes, and at which effort.

One markdown page holds both facts: the plan × model table (✅ / ❌ in a "Google AI Pro" column,
with footnotes for trials) and the effort rules for the CLI — "Most adjustable Gemini models offer
`Low`, `Medium` (default), and `High`", and the named models that "add a fourth level" which is
`xhigh` in the Antigravity CLI.

Only Google's own models on the paid plan are routes the Personal picks use. A Claude model
listed in Antigravity is a cross-vendor route: it is kept as *context*, because a Google listing
says nothing about a Claude entitlement, and its effort and billing there are not established.
Orchestrator has no fixed effort ("Effort isn't adjustable for Orchestrator") and is context too.
"""

from __future__ import annotations

import re

from ..naming import model_key, vendor_of
from . import plans

SOURCE = "plan-google-ai-pro"
PLAN = "google-ai-pro"
CLIENT = "Antigravity CLI"
LABEL = "Paid Google AI Pro · Antigravity CLI"
HOST = "antigravity.google"
URL = "https://antigravity.google/docs/models.md"
SITE_URL = "https://antigravity.google/docs/models"
PLANS_URL = "https://antigravity.google/docs/plans"

PRO_COLUMN = "Google AI Pro"
MIN_ROWS = 6
MIN_INCLUDED = 2

_BASE = re.compile(r"Most adjustable Gemini models offer (?P<levels>[^.]+?) thinking levels", re.I)
_EXTRA = re.compile(
    r"(?P<names>(?:\*\*[^*]+\*\*(?:\s*\([^)]*\))?(?:,\s*and\s+|,\s*|\s+and\s+)?)+)\s+add a fourth level[^.]*?`(?P<effort>xhigh)` in the \[Antigravity CLI\]",
    re.I,
)
_LEVEL_WORDS = {"low": "low", "medium": "medium", "high": "high"}


def _name(cell: str) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", cell)  # icons
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # links
    text = text.replace("\\*", "").replace("*", "")
    text = re.sub(r"\((?:thinking)\)", "", text, flags=re.I)
    return " ".join(text.split())


def _efforts(markdown: str) -> tuple[list[str], dict[str, list[str]]]:
    base = _BASE.search(markdown)
    if not base:
        raise ValueError("google-ai-pro: no thinking-level rule — page changed")
    words = re.findall(r"`(\w+)`", base["levels"])
    ladder = [_LEVEL_WORDS[w.lower()] for w in words if w.lower() in _LEVEL_WORDS]
    if ladder != ["low", "medium", "high"]:
        raise ValueError("google-ai-pro: the thinking-level rule changed — refused")
    extra: dict[str, list[str]] = {}
    found = _EXTRA.search(markdown)
    if not found:
        raise ValueError("google-ai-pro: no CLI mapping for the fourth level — page changed")
    for name in re.findall(r"\*\*([^*]+)\*\*", found["names"]):
        extra[model_key(name)] = [found["effort"]]
    return ladder, extra


def parse(raw: str) -> tuple[list[dict], dict]:
    header, body = plans.markdown_table(raw.splitlines(), "Model")
    if PRO_COLUMN not in header:
        raise ValueError("google-ai-pro: the model table has no Google AI Pro column — page changed")
    column = header.index(PRO_COLUMN)
    base, extra = _efforts(raw)
    rows = []
    for cells in body:
        if len(cells) <= column:
            continue
        name = _name(cells[0])
        cell = cells[column]
        key = model_key(name)
        if "✅" in cell:
            if name.lower() == "orchestrator":
                status, conditions = "context", "planner and executor; effort isn't adjustable for it"
            elif vendor_of(key) != "google":
                status, conditions = "context", "a cross-vendor route; paid, non-trial plans only"
            else:
                status = "included"
                conditions = "paid plan (or a trial with eligible devices)" if "†" in cell else ""
        elif "❌" in cell:
            status, conditions = "unavailable", "not on Google AI Pro"
        else:
            raise ValueError(f"google-ai-pro: unreadable Pro cell {cell!r} for {name}")
        gemini = status == "included" and key.startswith("gemini")
        rows.append(
            plans.row(
                PLAN, CLIENT, key, status,
                efforts=(base + extra.get(key, [])) if gemini else [],
                efforts_basis="Thinking levels and the CLI mapping, Choose a model" if gemini else "",
                source_name=name,
                source_url=SITE_URL,
                section_name="Reasoning model",
                conditions=conditions,
            )
        )
    included = sum(1 for row in rows if row["status"] == "included")
    if len(rows) < MIN_ROWS or included < MIN_INCLUDED:
        raise ValueError(f"google-ai-pro: read {len(rows)} rows, {included} included — page changed")
    unknown_extra = set(extra) - {row["model_key"] for row in rows}
    if unknown_extra:
        raise ValueError(f"google-ai-pro: the CLI mapping names models the table does not: {sorted(unknown_extra)}")
    meta = {
        "plan": PLAN,
        "client": CLIENT,
        "row_count": len(rows),
        "documents": [SITE_URL, PLANS_URL],
    }
    return rows, meta


async def fetch(client) -> tuple[list[dict], dict]:
    from ..failures import stage

    with stage("fetch"):
        raw = await plans.get(client, URL, HOST)
    return parse(raw)
