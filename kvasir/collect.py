"""Collection: fetch a source, archive it, and write down what happened.

Every poll produces a source_run row whether it worked or not. A source that has been
failing for two days must be visible on the page — a stale number presented as current is
the one failure mode this project cannot have.

A failure is stored as a closed category, the stage that broke and the HTTP status class —
never as exception text (`failures.py`). A first transient failure of a source in
`cadence.RETRY_SOURCES` stores one early retry deadline with the run; the scheduler claims it.
"""

from __future__ import annotations

import asyncio
import logging
import httpx

from . import cadence, db, recommend
from .collectors import MODULES
from .config import settings
from .failures import classify, public_error, stage

log = logging.getLogger("kvasir.collect")

# Scheduler ticks and manual refreshes take this lock, and "due" is decided under it, so two
# of them never walk the same source against someone else's site at once.
LOCK = asyncio.Lock()

# Read identifiers of the archived AI Stupid Level series. Nothing writes them any more; the
# drift tab and /api/drift still read them.
DRIFT_SERIES = "aisl-run"
DASHBOARD_SERIES = "aisl-dashboard"
BACKFILL_SOURCE = "stupidlevel-history"


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=settings.request_timeout_s,
        headers={"User-Agent": settings.user_agent, "Accept-Language": "en"},
        follow_redirects=True,
    )


def capture_recommendation() -> bool:
    """Archive the verdict the page would show right now — but only if it moved.

    A recommendation is a number the page displays, so it goes into the archive like any
    other reading; without it, "what did Kvasir say last Tuesday" has no answer. Runs off
    the archive alone, so it never adds a request to anyone else's site.
    """
    try:
        changed = recommend.capture(settings.db_path, settings)
        if changed:
            log.info("recommendation archived: the verdict moved")
        return changed
    except Exception:  # noqa: BLE001 - a failed capture must not fail the collection round
        log.exception("recommendation capture failed")
        return False


async def collect_source(source: str, http: httpx.AsyncClient, retry_of: int | None = None) -> dict:
    """Run one collector once and log the attempt. `retry_of` is the failed run it retries."""
    module = MODULES[source]
    started = cadence.iso(cadence.clock())
    try:
        rows, meta = await module.fetch(http)
        with stage("archive"):
            snapshot_id, changed = db.archive(settings.db_path, source, rows, meta)
            run_id = db.log_run(
                settings.db_path,
                source,
                started,
                True,
                changed,
                len(rows),
                None,
                snapshot_id,
                retry_of=retry_of,
                finished_at=cadence.iso(cadence.clock()),
            )
        log.info("collected %s: run %s, %d rows, changed=%s", source, run_id, len(rows), changed)
        return {"source": source, "ok": True, "rows": len(rows), "changed": changed}
    except Exception as exc:  # noqa: BLE001 - any failure is a data point, not a crash
        finished = cadence.clock()
        failure = classify(exc, now=finished)
        retry_at = cadence.retry_deadline(source, started, finished, failure, retry_of is not None)
        run_id = None
        try:
            run_id = db.log_run(
                settings.db_path,
                source,
                started,
                False,
                False,
                0,
                failure["category"],
                None,
                stage=failure["stage"],
                http_class=failure["http_class"],
                retry_at=retry_at,
                retry_of=retry_of,
                finished_at=cadence.iso(finished),
            )
        except Exception as log_exc:  # noqa: BLE001 - never recurse into the store that failed
            log.error(
                "collect %s: the run log could not be written (storage, %s)",
                source,
                type(log_exc).__name__,
            )
        # Only closed values: no exception text, URL, header or body reaches the log.
        log.warning(
            "collect %s failed: run=%s stage=%s class=%s category=%s type=%s retry_at=%s",
            source,
            run_id,
            failure["stage"],
            failure["http_class"],
            failure["category"],
            failure["type"],
            retry_at,
        )
        public = public_error(failure["category"], failure["stage"], failure["http_class"])
        return {"source": source, "ok": False, "error": public["last_error"], **public}


async def collect_all(sources: list[str] | None = None) -> list[dict]:
    """A manual round, under the scheduler's lock.

    It consumes a pending early retry (the run is logged as that retry, so no second one is
    scheduled) and honours a pause the server asked for.
    """
    async with LOCK, client() as http:
        results = []
        status = db.source_status(settings.db_path)
        for source in sources or list(MODULES):
            entry = status.get(source) or {}
            pause = cadence.server_backoff(source, entry, cadence.clock())
            if pause is not None:
                results.append(
                    {
                        "source": source,
                        "ok": False,
                        "skipped": True,
                        "error": "The source asked for a pause; the next attempt waits for it.",
                        "retry_at": cadence.iso(pause),
                    }
                )
                continue
            parent = None
            _, kind = cadence.next_due(source, entry)
            if kind == "retry" and entry.get("failing") and entry.get("last_run_id"):
                if db.claim_retry(settings.db_path, source, entry["last_run_id"]):
                    parent = entry["last_run_id"]
            results.append(await collect_source(source, http, retry_of=parent))
        capture_recommendation()
        return results
