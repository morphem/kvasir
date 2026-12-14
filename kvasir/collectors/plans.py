"""Shared reading rules for the three Personal plan sources.

Each plan source reads the public documents of one subscription and its native client: which
models the plan includes, which cost extra, and which efforts the client lets you select. A row
is one model on one plan:

    model_key  — the canonical key (`naming.model_key`), or a family when `family` is true
    effort     — always "default": a plan row is a fact about the model, never about one effort
    status     — included · extra_charge · unavailable · unknown · context
    efforts    — the efforts the client documents for this model; empty means "not stated",
                 and an unstated effort is never granted (the page says "Check effort")

`context` is a documented route the Personal picks do not use (a Claude model inside
Antigravity): it is shown, never planned. The planner (`kvasir/personal.py`) joins these rows
with the Artificial Analysis board.

The documents are prose for people, not an API. A parser that cannot find the plan's column,
the sections it reads, or enough rows raises, and the last good reading stays — the same rule as
`MIN_ROWS` in every other collector. A challenge page (an anti-bot interstitial) is refused
before any status check, so it is never retried around: the source goes amber and waits for
the next daily poll.
"""

from __future__ import annotations

import hashlib
import re

from ..naming import EFFORTS

STATUSES = ("included", "extra_charge", "unavailable", "unknown", "context")
LADDER = [effort for effort in EFFORTS if effort != "default"]

# Markers of an interstitial that asks a browser to prove itself. Read only from the start of
# the body, where such pages put them.
_CHALLENGE_MARKERS = (
    "challenge-platform",
    "cf-chl-",
    "<title>just a moment",
    "attention required! | cloudflare",
)


def refuse_challenge(response) -> None:
    """Raise if the response is a challenge page. Call it before `raise_for_status`.

    A challenge often comes with a 403 or 503; read as an HTTP error, a 503 would earn an early
    retry, and retrying a challenge is exactly what must not happen.
    """
    if (response.headers.get("cf-mitigated") or "").lower() == "challenge":
        raise ValueError("plan source: a challenge page was served — refused")
    head = (response.text or "")[:20000].lower()
    if any(marker in head for marker in _CHALLENGE_MARKERS):
        raise ValueError("plan source: a challenge page was served — refused")


def require_host(response, host: str) -> None:
    """The documents moved once already (developers.openai.com to learn.chatgpt.com). A redirect
    to another host is a move nobody reviewed, so the reading is refused."""
    final = getattr(getattr(response, "url", None), "host", None)
    if final is not None and final != host:
        raise ValueError(f"plan source: redirected to {final}, expected {host} — refused")


async def get(client, url: str, host: str) -> str:
    response = await client.get(url, follow_redirects=True)
    refuse_challenge(response)
    response.raise_for_status()
    require_host(response, host)
    return response.text


def squash(text: str) -> str:
    return " ".join((text or "").split())


def section(markdown: str, heading: str) -> str:
    """The body of a markdown section, from its heading to the next heading of any level."""
    lines = markdown.splitlines()
    for at, line in enumerate(lines):
        if line.lstrip("#").strip() == heading and line.startswith("#"):
            body = []
            for rest in lines[at + 1 :]:
                if rest.startswith("#"):
                    break
                body.append(rest)
            return "\n".join(body)
    raise ValueError(f"plan source: no section “{heading}” — page changed")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def markdown_table(lines: list[str], first_header: str) -> tuple[list[str], list[list[str]]]:
    """The first pipe table whose header starts with `first_header`, as (header, rows)."""
    for at, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        header = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not header or header[0].lower() != first_header.lower():
            continue
        body = []
        for row in lines[at + 2 :]:
            if not row.lstrip().startswith("|"):
                break
            body.append([cell.strip() for cell in row.strip().strip("|").split("|")])
        return header, body
    return [], []


def ladder_between(low: str, high: str) -> list[str]:
    return LADDER[LADDER.index(low) : LADDER.index(high) + 1]


def efforts_in(text: str) -> list[str]:
    """Effort names written as code (`low`, `xhigh`), in ladder order, no repeats."""
    found = set(re.findall(r"`(low|medium|high|xhigh|max)`", text))
    return [effort for effort in LADDER if effort in found]


def row(
    plan: str,
    client: str,
    key: str,
    status: str,
    *,
    efforts: list[str] | None = None,
    source_name: str,
    source_url: str,
    section_name: str,
    conditions: str = "",
    family: bool = False,
    efforts_basis: str = "",
) -> dict:
    if status not in STATUSES:
        raise ValueError(f"plan source: unknown status {status}")
    return {
        "model_key": key,
        "effort": "default",
        "plan": plan,
        "client": client,
        "status": status,
        "efforts": list(efforts or []),
        "efforts_basis": efforts_basis,
        "family": family,
        "source_name": source_name,
        "source_url": source_url,
        "section": section_name,
        "conditions": conditions,
    }
