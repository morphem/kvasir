"""Collection failures: where a run broke, what kind of failure it was, and what the page may say.

A failure is stored as a closed category code, never as exception text. Exception text can
carry a URL, a header, part of a response body or a token, and cutting it to 500 characters
removes none of those. The page, `/api/health` and the operator's `/api/refresh` read the
category through `public_error()`, the one place that turns a stored row into words. Rows
written before the categories existed hold raw text: they are read through the same function
and only their exception type name is used, to choose a category.

The fetch wrappers mark the boundary that failed with `stage()`. The original exception is
re-raised unchanged with the stage attached, so classification sees the real type and its
cause chain, and the pure parsers do not change.
"""

from __future__ import annotations

import sqlite3
import ssl
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import httpx

# The closed public vocabulary. Nothing outside these sets leaves the process.
CATEGORIES = ("transport", "upstream", "invalid_data", "storage", "unknown")
STAGES = ("board", "variant", "release", "off_board", "merge", "agents_page", "fetch", "archive")
HTTP_CLASSES = (4, 5)

MESSAGES = {
    "transport": "The source did not answer: the connection failed or timed out.",
    "upstream": "The source answered with an HTTP error.",
    "invalid_data": "The source answered, but its data failed the checks, so it was refused.",
    "storage": "The reading could not be written to the archive.",
    "unknown": "The collection failed for a reason that is not classified.",
}

# The statuses that say "try again soon". Every other 4xx and 5xx waits for the regular poll.
TRANSIENT_STATUSES = (500, 502, 503, 504)
# A Retry-After longer than this is not a backoff we plan around: the regular poll recovers.
MAX_RETRY_AFTER = timedelta(days=2)

# Exception type names of rows written before the categories existed.
_LEGACY_TYPES = {
    "ReadTimeout": "transport",
    "ConnectTimeout": "transport",
    "WriteTimeout": "transport",
    "PoolTimeout": "transport",
    "TimeoutException": "transport",
    "ConnectError": "transport",
    "ReadError": "transport",
    "WriteError": "transport",
    "RemoteProtocolError": "transport",
    "HTTPStatusError": "upstream",
    "ValueError": "invalid_data",
    "JSONDecodeError": "invalid_data",
    "OperationalError": "storage",
    "DatabaseError": "storage",
    "IntegrityError": "storage",
}


STAGE_ATTR = "kvasir_stage"


@contextmanager
def stage(name: str):
    """Tag any failure inside the block with `name`, unless an inner block tagged it first.

    The tag is an attribute on the exception itself, which is re-raised unchanged: callers and
    tests still see the original type (a refused page is still a ValueError) and its chain.
    """
    try:
        yield
    except Exception as exc:
        if getattr(exc, STAGE_ATTR, None) is None:
            try:
                setattr(exc, STAGE_ATTR, name)
            except AttributeError:  # an exception type with __slots__: leave it untagged
                pass
        raise


def _is_certificate_error(exc: BaseException) -> bool:
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        if isinstance(exc, ssl.SSLError):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def retry_after(response: httpx.Response | None, now: datetime) -> datetime | None:
    """A valid Retry-After as an absolute UTC time, or None. Seconds or an HTTP date."""
    if response is None:
        return None
    raw = (response.headers.get("retry-after") or "").strip()
    if not raw:
        return None
    if raw.isdigit():
        when = now + timedelta(seconds=int(raw))
    else:
        try:
            when = parsedate_to_datetime(raw)
        except (TypeError, ValueError, IndexError):
            return None
        if when is None:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
    if when <= now or when - now > MAX_RETRY_AFTER:
        return None
    return when.astimezone(timezone.utc)


def classify(exc: BaseException, default_stage: str = "fetch", now: datetime | None = None) -> dict:
    """What failed, as values from the closed sets above, plus what the scheduler needs.

    `transient` says one early retry may help; `retry_after` is the server's own backoff.
    Neither is ever shown.
    """
    now = now or datetime.now(timezone.utc)
    cause, tagged = exc, getattr(exc, STAGE_ATTR, None)
    out = {
        "category": "unknown",
        "stage": tagged if tagged in STAGES else default_stage,
        "http_class": None,
        "transient": False,
        "retry_after": None,
        "type": type(cause).__name__,
    }
    if isinstance(cause, httpx.HTTPStatusError):
        status = cause.response.status_code
        out["category"] = "upstream"
        out["http_class"] = status // 100 if status // 100 in HTTP_CLASSES else None
        out["transient"] = status in TRANSIENT_STATUSES
        out["retry_after"] = retry_after(cause.response, now)
    elif isinstance(cause, (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)):
        out["category"] = "transport"
        # A certificate error does not heal in five minutes; it is configuration.
        out["transient"] = not _is_certificate_error(cause)
    elif isinstance(cause, sqlite3.Error):
        out["category"] = "storage"
    elif isinstance(cause, ValueError):
        out["category"] = "invalid_data"
    return out


def public_error(error: str | None, stage_value: str | None = None, http_class=None) -> dict:
    """The only form of a stored failure that leaves the process.

    `error` is a category code for new rows and raw exception text for legacy rows; legacy
    text is reduced to its type name to pick a category and then discarded.
    """
    if error in CATEGORIES:
        category = error
    else:
        type_name = (error or "").split(":", 1)[0].strip()
        category = _LEGACY_TYPES.get(type_name, "unknown")
    try:
        klass = int(http_class) if http_class is not None else None
    except (TypeError, ValueError):
        klass = None
    return {
        "error_category": category,
        "stage": stage_value if stage_value in STAGES else None,
        "http_class": klass if klass in HTTP_CLASSES and category == "upstream" else None,
        "last_error": MESSAGES[category],
    }
