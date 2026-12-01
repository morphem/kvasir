"""LiveNerf — one model, one harness: does Opus 5.5 through Claude Code get quietly worse?

An independent, pre-registered drift series (MIT licence): a frozen panel of knowledge and
reasoning questions (GPQA Diamond, MMLU-Pro, competition math, AIME) run once a day through
headless Claude Code on a Claude Max subscription, compared in 10-day windows with launch week.
Its README carries the results table; the collector reads that table and nothing else.

It is a note on the Drift tab, not a veto and not a score: it measures one model, not coding,
and not through Copilot. The page says all three next to the number.

The README is prose for people, not an API, so the parser refuses a half-read table: no
"decision" column, or fewer than MIN_ROWS windows, raises, and the last good reading stays.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from ..naming import model_key

SOURCE = "livenerf"
URL = "https://raw.githubusercontent.com/ninjahawk/livenerf/main/README.md"
SITE_URL = "https://github.com/ninjahawk/livenerf"
LABEL = "LiveNerf"
LICENSE = "MIT"

MIN_ROWS = 2

# The model is named in the README's badge; the series has tracked Opus 5.5 since day 0.
_MODEL = re.compile(r'alt="Model:\s*([^"]+)"')
_DEFAULT_MODEL = "Claude Opus 5.5"
_DAYS = re.compile(r"days?\s+(\d+)\s*[–-]\s*(\d+)")
_FROM = re.compile(r"from\s+(\d{4}-\d{2}-\d{2})")
# "+0.031 ± 0.024 (78 items)" -> (+0.031, 0.024)
_DELTA = re.compile(r"([+\-−]?\d*\.?\d+)\s*±\s*(\d*\.?\d+)")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _delta(text: str) -> tuple[float | None, float | None]:
    found = _DELTA.search(text or "")
    if not found:
        return None, None
    return float(found.group(1).replace("−", "-")), float(found.group(2))


def _number(text: str) -> float | None:
    try:
        return float((text or "").replace(",", "").split()[0])
    except (ValueError, IndexError):
        return None


def _table(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    """The first markdown table whose header names a decision column."""
    for at, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        header = [cell.lower() for cell in _cells(line)]
        if "decision" not in header:
            continue
        body = []
        for row in lines[at + 2 :]:
            if not row.lstrip().startswith("|"):
                break
            body.append(_cells(row))
        return header, body
    return [], []


def parse(raw: str) -> tuple[list[dict], dict]:
    header, body = _table(raw.splitlines())
    if not header:
        raise ValueError("livenerf: no results table with a decision column — README changed")

    def column(*names: str) -> int | None:
        for index, cell in enumerate(header):
            if any(cell.startswith(name) for name in names):
                return index
        return None

    cols = {
        "number": column("#"),
        "window": column("window"),
        "samples": column("samples"),
        "score": column("score"),
        "delta": column("δ vs baseline"),
        "tokens": column("output tok"),
        "control": column("control"),
        "cli": column("cli"),
        "decision": column("decision"),
    }
    model_match = _MODEL.search(raw)
    model = model_match.group(1).strip() if model_match else _DEFAULT_MODEL
    key = model_key(model)

    def cell(row: list[str], name: str) -> str:
        index = cols[name]
        return row[index] if index is not None and index < len(row) else ""

    rows = []
    for row in body:
        number = _number(cell(row, "number"))
        decision = cell(row, "decision").strip().lower()
        window = cell(row, "window")
        days = _DAYS.search(window)
        start = _FROM.search(window)
        if number is None or not decision or not days or not start:
            continue
        first, last = int(days.group(1)), int(days.group(2))
        starts = date.fromisoformat(start.group(1))
        delta, delta_se = _delta(cell(row, "delta"))
        control, control_se = _delta(cell(row, "control"))
        score, score_se = _delta(cell(row, "score"))
        rows.append(
            {
                "model_key": key,
                # The README publishes no effort for the series; the page says so beside it.
                "effort": "default",
                "window": int(number),
                "days": [first, last],
                "starts": starts.isoformat(),
                "ends": (starts + timedelta(days=last - first)).isoformat(),
                "samples": _number(cell(row, "samples")),
                "score": score,
                "score_se": score_se,
                "baseline": decision == "baseline",
                "delta": delta,
                "delta_se": delta_se,
                "output_tokens": _number(cell(row, "tokens")),
                "control_delta": control,
                "control_delta_se": control_se,
                "cli": cell(row, "cli"),
                "decision": decision,
            }
        )
    if len(rows) < MIN_ROWS:
        raise ValueError(f"livenerf: read {len(rows)} windows — README changed")
    return rows, {"model": model, "row_count": len(rows), "license": LICENSE}


async def fetch(client) -> tuple[list[dict], dict]:
    response = await client.get(URL)
    response.raise_for_status()
    return parse(response.text)
