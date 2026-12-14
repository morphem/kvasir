"""When each source is due: the regular interval, one early retry, and a server's backoff.

One calculation serves the scheduler (`scheduler.due`) and the countdown on the page
(`api._next_run`), so the page never promises a time the loop does not keep.

The newest run of a source decides. Its `retry_at` means one of two things:

- before the regular due time: one early retry of a transient failure (`kind == "retry"`);
- at or after it: the server asked for a longer pause, so the regular poll waits until then.

Without a `retry_at` the source is due one interval after its newest attempt started.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .config import settings

# The early retry, by source. A source is added here, not by a flag in the module. The plan
# sources are daily: one transient failure would otherwise cost a day of the 48-hour grace.
RETRY_SOURCES = frozenset(
    {"artificialanalysis", "aa-agents", "plan-chatgpt-plus", "plan-claude-pro", "plan-google-ai-pro"}
)
PLAN_SOURCES = ("plan-chatgpt-plus", "plan-claude-pro", "plan-google-ai-pro")
RETRY_DELAY = timedelta(minutes=5)


def clock() -> datetime:
    """The scheduler's clock — one function, so tests can move it."""
    return datetime.now(timezone.utc)


def interval_minutes(source: str) -> int:
    if source in PLAN_SOURCES:
        return settings.interval_plans
    return {
        "artificialanalysis": settings.interval_aa,
        "copilot": settings.interval_copilot,
        "aa-agents": settings.interval_aa_agents,
        "livenerf": settings.interval_livenerf,
    }.get(source, 720)


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def regular_due(source: str, started_at: str | None) -> datetime | None:
    stamp = parse_time(started_at)
    return None if stamp is None else stamp + timedelta(minutes=interval_minutes(source))


def next_due(source: str, entry: dict | None) -> tuple[datetime | None, str]:
    """(when, kind): kind is "regular" or "retry". `when` None means due now (never run)."""
    entry = entry or {}
    regular = regular_due(source, entry.get("last_run"))
    if regular is None:
        return None, "regular"
    pending = parse_time(entry.get("retry_at")) if entry.get("failing") else None
    if pending is None:
        return regular, "regular"
    if pending < regular:
        return pending, "retry"
    return pending, "regular"


def due_kind(source: str, entry: dict | None, now: datetime | None = None) -> str | None:
    """None when not due; "regular" or "retry" when it is."""
    now = now or clock()
    when, kind = next_due(source, entry)
    if when is None or now >= when:
        return kind
    return None


def retry_deadline(
    source: str,
    started_at: str,
    finished: datetime,
    failure: dict,
    is_retry: bool,
) -> str | None:
    """The `retry_at` to store with a failed run, or None.

    An early retry only for a first failure (not itself a retry) of a source in
    RETRY_SOURCES, in transport or a transient 5xx: five minutes after it finished, or later if
    the server said so. Never for 4xx, certificate errors, refused data or storage errors. A
    deadline that reaches the regular due time is no early retry; it is kept only when the
    server asked for that longer pause, and then it defers the regular poll — also after a
    failed retry.
    """
    if source not in RETRY_SOURCES:
        return None
    regular = regular_due(source, started_at)
    if regular is None:
        return None
    server = failure.get("retry_after")
    if failure.get("transient") and not is_retry:
        deadline = finished + RETRY_DELAY
        if server and server > deadline:
            deadline = server
        if deadline < regular or (server and deadline > regular):
            return iso(deadline)
        return None
    if server and server > regular:
        return iso(server)
    return None


def server_backoff(source: str, entry: dict | None, now: datetime | None = None) -> datetime | None:
    """A pending pause the server asked for, still in the future — a manual run honours it.

    Our own five-minute delay is not a backoff: a deadline later than it, or past the regular
    due time, came from a Retry-After.
    """
    entry = entry or {}
    if not entry.get("failing"):
        return None
    pending = parse_time(entry.get("retry_at"))
    now = now or clock()
    if pending is None or pending <= now:
        return None
    finished = parse_time(entry.get("last_finished_at"))
    regular = regular_due(source, entry.get("last_run"))
    if finished is not None and pending > finished + RETRY_DELAY:
        return pending
    if regular is not None and pending >= regular:
        return pending
    return None
