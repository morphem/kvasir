"""The polling loop.

One loop, waking every minute, asking each source "are you due?" — the due check reads the
last successful run out of the database, so a restart never loses the schedule and a
container that was down for a day catches up immediately instead of waiting a full
interval.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from . import db
from .collect import (
    BACKFILL_SOURCE,
    LOCK,
    backfill_drift,
    capture_recommendation,
    client,
    collect_source,
)
from .collectors import MODULES, RETIRED_SOURCES
from .config import settings

log = logging.getLogger("kvasir.scheduler")

TICK_SECONDS = 60


def interval_minutes(source: str) -> int:
    return {
        "stupidlevel": settings.interval_stupidlevel,
        "artificialanalysis": settings.interval_aa,
        "copilot": settings.interval_copilot,
        "aa-agents": settings.interval_aa_agents,
        "livenerf": settings.interval_livenerf,
        BACKFILL_SOURCE: settings.interval_backfill,
    }.get(source, 720)


def due(source: str, status: dict) -> bool:
    entry = status.get(source) or {}
    last_run = entry.get("last_run")
    if not last_run:
        return True
    try:
        stamp = datetime.fromisoformat(last_run)
    except ValueError:
        return True
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - stamp >= timedelta(minutes=interval_minutes(source))


async def tick() -> None:
    """Collect whatever is due, once.

    "Due" is decided *inside* the lock. Deciding it before, as this loop once did, meant a tick
    that had to wait for another collection — the boot catch-up, a manual refresh — then
    collected the same stale list again: every source was polled twice on each restart.
    """
    async with LOCK:
        status = db.source_status(settings.db_path)
        pending = [source for source in MODULES if due(source, status)]
        # The run history is due on its own clock, tracked in the same run log, so a
        # restart neither loses nor repeats it. A retired source is not polled at all: only
        # MODULES are, and the backfill is gated here because it is not a module.
        backfill_due = BACKFILL_SOURCE not in RETIRED_SOURCES and due(BACKFILL_SOURCE, status)
        if not (pending or backfill_due):
            return
        async with client() as http:
            for source in pending:
                await collect_source(source, http)
            if backfill_due:
                await backfill_drift(http)
    # Fresh data may have moved the verdict, and a drift backfill can flip the veto on its
    # own; either way the decision goes to the archive.
    capture_recommendation()


async def run_forever() -> None:
    """Tick at once, then every minute — the first tick is the boot-time catch-up."""
    while True:
        try:
            await tick()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - the loop must outlive any single failure
            log.exception("scheduler tick failed")
        await asyncio.sleep(TICK_SECONDS)
