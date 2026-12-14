"""Source collectors.

Each collector is a module with three things:

    SOURCE  — stable id, also the key used in the database and the API
    URL     — where the data comes from, shown in the UI next to every number
    parse() — pure function from raw response text to (rows, meta) (Artificial Analysis has
              parse_board(), parse_variant() and merge() instead: its data spans pages)
    fetch() — network wrapper around parse()

Keeping parse() pure is what makes the parsers testable against the saved fixtures in
tests/fixtures/, which is the only defence against a source silently changing shape.
"""

from __future__ import annotations

from . import (
    aa_agents,
    artificialanalysis,
    copilot,
    livenerf,
    personal_chatgpt,
    personal_claude,
    personal_google,
    stupidlevel,
)

# The sources that are polled. AI Stupid Level is not one of them any more (see RETIRED_SOURCES);
# its module stays for its parser and its fixture test. The coding agent index and LiveNerf are
# context on the page, never an input to a pick: a failure there leaves the verdict untouched.
# The three plan sources feed only the Personal lens (`kvasir/personal.py`); the organisation's
# verdict never reads them.
MODULES = {
    m.SOURCE: m
    for m in (
        artificialanalysis, copilot, aa_agents, livenerf,
        personal_chatgpt, personal_claude, personal_google,
    )
}
# The Personal plan sources, in the order the page names them.
PLAN_MODULES = (personal_chatgpt, personal_claude, personal_google)

SOURCE_LABELS = {
    "artificialanalysis": "Artificial Analysis",
    "stupidlevel": "AI Stupid Level",
    "copilot": "GitHub Copilot",
    "aa-agents": "AA Coding Agents",
    "livenerf": "LiveNerf",
    personal_chatgpt.SOURCE: personal_chatgpt.LABEL,
    personal_claude.SOURCE: personal_claude.LABEL,
    personal_google.SOURCE: personal_google.LABEL,
}

# Sources that are no longer polled but whose readings stay in the archive. CursorBench scored
# the board until 2026-09-22 and the old speed reader timed it; their snapshots remain readable
# through /api/history, because a number the page once showed must stay findable.
# AI Stupid Level stopped on 2026-11-26: its data API became paid-only (402 plan_required), and
# its terms forbid scraping. Its run-history backfill stopped with it.
RETIRED_SOURCES = {
    "cursorbench": "CursorBench",
    "speed": "Artificial Analysis (JSON-LD speed)",
    "stupidlevel": "AI Stupid Level",
    "stupidlevel-history": "AI Stupid Level (run history)",
}

# Retired sources whose last reading the page still shows (the drift tab): when and why they
# stopped. The page says this next to every number it shows from them.
ARCHIVED_ON_PAGE = {
    "stupidlevel": {
        "retired_on": "2026-11-26",
        "reason": "its data API became paid-only",
        "url": stupidlevel.SITE_URL,
    },
}

__all__ = [
    "ARCHIVED_ON_PAGE",
    "aa_agents",
    "MODULES",
    "PLAN_MODULES",
    "RETIRED_SOURCES",
    "SOURCE_LABELS",
    "artificialanalysis",
    "copilot",
    "livenerf",
    "personal_chatgpt",
    "personal_claude",
    "personal_google",
    "stupidlevel",
]
