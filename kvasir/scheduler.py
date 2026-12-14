"""The polling loop.

One loop, waking every minute, asking each source "are you due?". The due check reads the
newest run of each source out of the database — failed or not — so a restart never loses
the schedule, and a container that was down for a day catches up immediately instead of
waiting a full interval. The newest run may also hold one early retry deadline, or a pause
the server asked for (`cadence.next_due`).
"""

from __future__ import annotations

import asyncio
import logging

from . import cadence, db
from .collect import LOCK, capture_recommendation, client, collect_source
from .collectors import MODULES
from .config import settings

log = logging.getLogger("kvasir.scheduler")

TICK_SECONDS = 60

interval_minutes = cadence.interval_minutes


def due(source: str, status: dict) -> bool:
    return cadence.due_kind(source, status.get(source)) is not None


async def tick() -> None:
    """Collect whatever is due, once.

    "Due" is decided *inside* the lock. Deciding it before, as this loop once did, meant a tick
    that had to wait for another collection — a manual refresh — then collected the same stale
    list again. A due retry is claimed in the database first; only the claimant runs it.
    """
    async with LOCK:
        status = db.source_status(settings.db_path)
        pending: list[tuple[str, int | None]] = []
        for source in MODULES:
            entry = status.get(source)
            kind = cadence.due_kind(source, entry)
            if kind == "retry":
                parent = entry.get("last_run_id")
                if parent and db.claim_retry(settings.db_path, source, parent):
                    pending.append((source, parent))
            elif kind == "regular":
                pending.append((source, None))
        if not pending:
            return
        async with client() as http:
            for source, parent in pending:
                await collect_source(source, http, retry_of=parent)
    # Fresh data may have moved the verdict; the decision goes to the archive.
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
