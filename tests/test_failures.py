"""Collection failures: closed categories, safe public errors, rolling counts and one early retry.

All offline: a mock transport stands in for the sources and `cadence.clock` is a fake clock.
"""

import asyncio
import dataclasses
import sqlite3
import ssl
import tempfile
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from conftest import fixture
from fastapi.testclient import TestClient

from kvasir import api, cadence, collect, db, failures, scheduler
from kvasir.collectors import aa_agents, artificialanalysis
from kvasir.config import Settings

TOKEN = "tok_SECRET_abc123"
LEGACY = f"HTTPStatusError: Client error '401' for url 'https://example.test/api?key={TOKEN}'"
T0 = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, start=T0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture()
def local(monkeypatch):
    settings = Settings(data_dir=tempfile.mkdtemp(prefix="kvasir-fail-"))
    db.init(settings.db_path)
    for module in (api, collect, scheduler):
        monkeypatch.setattr(module, "settings", settings)
    monkeypatch.setattr(collect, "capture_recommendation", lambda: False)
    lock = asyncio.Lock()  # one per test: a lock that saw contention is bound to its event loop
    monkeypatch.setattr(collect, "LOCK", lock)
    monkeypatch.setattr(scheduler, "LOCK", lock)
    monkeypatch.setattr(scheduler, "capture_recommendation", lambda: False)
    clock = Clock()
    monkeypatch.setattr(cadence, "clock", clock)
    return settings, clock


def runs(settings, source):
    with db.connect(settings.db_path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM source_run WHERE source=? ORDER BY id", (source,))]


def status(settings, source, clock):
    return db.source_status(settings.db_path, now=clock())[source]


class Upstream:
    """A scripted source: each request takes the next answer."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = 0

    def __call__(self, request):
        self.calls += 1
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def mock(upstream):
    return httpx.AsyncClient(transport=httpx.MockTransport(upstream))


def run(coro):
    return asyncio.run(coro)


async def collect_once(source, upstream, retry_of=None):
    async with mock(upstream) as http:
        return await collect.collect_source(source, http, retry_of=retry_of)


def agents_ok():
    return httpx.Response(200, text=fixture("artificialanalysis-coding-agents.html"))


# --- storage -------------------------------------------------------------------------------


def test_an_old_database_migrates_twice_without_rewriting_history():
    path = tempfile.mkdtemp(prefix="kvasir-old-") + "/kvasir.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """CREATE TABLE source_run (
             id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, started_at TEXT NOT NULL,
             finished_at TEXT, ok INTEGER NOT NULL DEFAULT 0, changed INTEGER NOT NULL DEFAULT 0,
             row_count INTEGER NOT NULL DEFAULT 0, error TEXT, snapshot_id INTEGER);"""
    )
    conn.execute(
        "INSERT INTO source_run(source, started_at, ok, error) VALUES ('copilot', '2026-12-01T00:00:00+00:00', 0, ?)",
        (LEGACY,),
    )
    conn.commit()
    conn.close()

    db.init(path)
    db.init(path)
    with db.connect(path) as conn:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(source_run)")}
        legacy = dict(conn.execute("SELECT * FROM source_run").fetchone())
    assert {"stage", "http_class", "retry_at", "retry_of"} <= columns
    assert legacy["error"] == LEGACY  # history is not rewritten
    assert legacy["stage"] is None and legacy["retry_at"] is None
    # An old writer that names only the old columns still inserts.
    with db.connect(path) as conn:
        conn.execute("INSERT INTO source_run(source, started_at, ok) VALUES ('copilot', '2026-12-02T00:00:00+00:00', 1)")
    entry = db.source_status(path)["copilot"]
    assert entry["failing"] is False and entry["runs"] == 2


def test_a_legacy_error_with_a_token_never_leaves_the_process(local, monkeypatch):
    settings, clock = local
    clock.now = datetime.now(timezone.utc)
    rows, meta = aa_agents.parse(fixture("artificialanalysis-coding-agents.html"))
    db.archive(settings.db_path, "aa-agents", rows, meta)
    db.log_run(settings.db_path, "aa-agents", db.now_iso(), False, False, 0, LEGACY, None)
    db.log_run(settings.db_path, "stupidlevel-history", db.now_iso(), False, False, 0, f"RuntimeError: {TOKEN}", None)
    entry = db.source_status(settings.db_path)["aa-agents"]
    assert entry["error_category"] == "upstream" and entry["stage"] is None and entry["http_class"] is None
    assert entry["last_error"] == failures.MESSAGES["upstream"]

    with TestClient(api.app) as client:
        for path in ("/api/health", "/api/view"):
            body = client.get(path).text
            assert TOKEN not in body and "example.test" not in body, path
        view = client.get("/api/view").json()
        source = view["sources"]["aa-agents"]
        assert source["failing"] is True and source["error_category"] == "upstream"
        assert view["drift_history"]["error_category"] == "unknown"
        assert view["drift_history"]["last_error"] == failures.MESSAGES["unknown"]
        assert "retry_at" not in client.get("/api/health").json()["sources"]["aa-agents"]

        # The operator's refresh answers with the same public form, never the exception text.
        monkeypatch.setattr(api, "settings", dataclasses.replace(settings, refresh_token="op"))
        monkeypatch.setattr(api, "_last_manual_refresh", 0.0)

        async def leaky(http):
            raise RuntimeError(f"Authorization: Bearer {TOKEN} https://example.test/x")

        monkeypatch.setattr(aa_agents, "fetch", leaky)
        answer = client.post("/api/refresh", params={"source": "aa-agents"}, headers={"X-Refresh-Token": "op"})
        assert answer.status_code == 200
        assert TOKEN not in answer.text and "example.test" not in answer.text
        result = answer.json()["results"][0]
        assert result["error_category"] == "unknown" and result["stage"] == "fetch"
        assert result["error"] == failures.MESSAGES["unknown"]
    assert runs(settings, "aa-agents")[-1]["error"] == "unknown"  # a category, not text


def test_rolling_windows_include_their_lower_bound_and_retries(local):
    settings, clock = local
    path = settings.db_path
    at = lambda **d: cadence.iso(T0 - timedelta(**d))  # noqa: E731
    db.log_run(path, "copilot", at(days=31), False, False, 0, "transport", None)
    db.log_run(path, "copilot", at(days=30), False, False, 0, "transport", None)  # on the bound
    db.log_run(path, "copilot", at(days=7, seconds=1), True, True, 5, None, None)
    db.log_run(path, "copilot", at(days=7), False, False, 0, "upstream", None, http_class=5)
    db.log_run(path, "copilot", at(hours=1), False, False, 0, "transport", None, retry_of=4)
    entry = status(settings, "copilot", clock)
    assert (entry["runs"], entry["failures"]) == (5, 4)
    assert (entry["runs_30d"], entry["failures_30d"]) == (4, 3)
    assert (entry["runs_7d"], entry["failures_7d"]) == (2, 2)
    assert entry["consecutive_failures"] == 2


def test_the_streak_counts_by_id_and_an_unchanged_success_clears_it(local):
    settings, clock = local
    path = settings.db_path
    same = cadence.iso(T0)
    for _ in range(3):
        db.log_run(path, "livenerf", same, False, False, 0, "transport", None)
    assert status(settings, "livenerf", clock)["consecutive_failures"] == 3  # no success at all
    db.log_run(path, "livenerf", same, True, False, 4, None, None)  # unchanged reading
    healed = status(settings, "livenerf", clock)
    assert healed["consecutive_failures"] == 0 and healed["failing"] is False
    assert "last_error" not in healed and healed["failures"] == 3
    db.log_run(path, "livenerf", same, False, False, 0, "invalid_data", None)
    assert status(settings, "livenerf", clock)["consecutive_failures"] == 1


# --- classification ------------------------------------------------------------------------


def _status_error(code, headers=None):
    request = httpx.Request("GET", "https://example.test/")
    return httpx.HTTPStatusError("x", request=request, response=httpx.Response(code, headers=headers, request=request))


def test_failures_fall_into_closed_categories():
    assert failures.classify(httpx.ReadTimeout("x"))["category"] == "transport"
    assert failures.classify(httpx.ReadTimeout("x"))["transient"] is True
    assert failures.classify(httpx.ConnectError("x"))["http_class"] is None
    certificate = httpx.ConnectError("x")
    certificate.__cause__ = ssl.SSLCertVerificationError("bad cert")
    assert failures.classify(certificate)["transient"] is False
    for code, klass, transient in ((503, 5, True), (500, 5, True), (501, 5, False), (403, 4, False), (429, 4, False)):
        out = failures.classify(_status_error(code))
        assert (out["category"], out["http_class"], out["transient"]) == ("upstream", klass, transient), code
    assert failures.classify(ValueError("x"))["category"] == "invalid_data"
    assert failures.classify(sqlite3.OperationalError("x"))["category"] == "storage"
    assert failures.classify(KeyError("x"))["category"] == "unknown"
    with pytest.raises(ValueError) as caught, failures.stage("merge"), failures.stage("off_board"):
        raise ValueError("refused")
    assert failures.classify(caught.value)["stage"] == "off_board"  # the innermost tag wins


def test_retry_after_is_read_as_seconds_or_a_date_and_ignored_when_invalid():
    now = T0
    response = lambda value: httpx.Response(503, headers={"Retry-After": value})  # noqa: E731
    assert failures.retry_after(response("600"), now) == now + timedelta(seconds=600)
    assert failures.retry_after(response("Mon, 14 Dec 2026 10:00:00 GMT"), now) == now + timedelta(hours=1)
    for bad in ("soon", "-5", "0", "Mon, 14 Dec 2026 08:00:00 GMT", str(10 * 86400)):
        assert failures.retry_after(response(bad), now) is None, bad


def test_public_errors_come_only_from_the_allowlists():
    assert failures.public_error("upstream", "board", 5) == {
        "error_category": "upstream",
        "stage": "board",
        "http_class": 5,
        "last_error": failures.MESSAGES["upstream"],
    }
    odd = failures.public_error("<script>", "https://x", 7)
    assert odd["error_category"] == "unknown" and odd["stage"] is None and odd["http_class"] is None
    assert failures.public_error("transport", None, 5)["http_class"] is None  # no class without HTTP


# --- the early retry -----------------------------------------------------------------------


def test_a_timeout_is_retried_once_after_five_minutes_and_recovery_clears_the_streak(local, monkeypatch):
    settings, clock = local
    run(collect_once("aa-agents", Upstream(httpx.ReadTimeout("slow"))))
    first = runs(settings, "aa-agents")[-1]
    assert (first["error"], first["stage"], first["http_class"]) == ("transport", "agents_page", None)
    assert first["retry_at"] == cadence.iso(T0 + timedelta(minutes=5))
    assert not db.latest(settings.db_path, "aa-agents")[0]  # a failed fetch writes no snapshot

    from kvasir.collectors import MODULES

    for other in (source for source in MODULES if source != "aa-agents"):  # just polled: not due
        db.log_run(settings.db_path, other, cadence.iso(T0), True, False, 1, None, None)
    upstream = Upstream(agents_ok())
    monkeypatch.setattr(scheduler, "client", lambda: mock(upstream))
    clock.advance(minutes=4)
    run(scheduler.tick())
    assert upstream.calls == 0  # not yet
    # A restart before the claim keeps the deadline: it lives in the database.
    assert status(settings, "aa-agents", clock)["retry_at"] == first["retry_at"]
    clock.advance(minutes=1)
    run(scheduler.tick())
    retry = runs(settings, "aa-agents")[-1]
    assert upstream.calls == 1 and retry["ok"] == 1 and retry["retry_of"] == first["id"]
    assert runs(settings, "aa-agents")[0]["retry_at"] is None  # claimed
    healed = status(settings, "aa-agents", clock)
    assert healed["consecutive_failures"] == 0 and healed["failing"] is False


def test_a_failed_retry_schedules_no_second_one_and_the_regular_interval_resumes(local):
    settings, clock = local
    run(collect_once("artificialanalysis", Upstream(httpx.Response(503))))
    parent = runs(settings, "artificialanalysis")[-1]
    assert (parent["stage"], parent["http_class"]) == ("board", 5) and parent["retry_at"]
    clock.advance(minutes=5)
    entry = status(settings, "artificialanalysis", clock)
    assert cadence.due_kind("artificialanalysis", entry, clock()) == "retry"
    assert db.claim_retry(settings.db_path, "artificialanalysis", parent["id"]) is True
    run(collect_once("artificialanalysis", Upstream(httpx.Response(502)), retry_of=parent["id"]))
    retry = runs(settings, "artificialanalysis")[-1]
    assert retry["retry_of"] == parent["id"] and retry["retry_at"] is None
    entry = status(settings, "artificialanalysis", clock)
    when, kind = cadence.next_due("artificialanalysis", entry)
    assert kind == "regular" and when == T0 + timedelta(minutes=5 + settings.interval_aa)
    assert entry["consecutive_failures"] == 2


def test_a_longer_retry_after_delays_the_retry_and_a_manual_run_honours_it(local, monkeypatch):
    settings, clock = local
    run(collect_once("artificialanalysis", Upstream(httpx.Response(503, headers={"Retry-After": "1200"}))))
    parent = runs(settings, "artificialanalysis")[-1]
    assert parent["retry_at"] == cadence.iso(T0 + timedelta(minutes=20))
    entry = status(settings, "artificialanalysis", clock)
    assert cadence.next_due("artificialanalysis", entry)[1] == "retry"
    monkeypatch.setattr(collect, "client", lambda: mock(Upstream(httpx.Response(200))))
    result = run(collect.collect_all(["artificialanalysis"]))[0]
    assert result["skipped"] is True and result["retry_at"] == parent["retry_at"]
    assert len(runs(settings, "artificialanalysis")) == 1  # nothing was sent


def test_a_retry_after_past_the_regular_time_defers_the_regular_poll(local):
    settings, clock = local
    hours = settings.interval_aa // 60 + 1
    upstream = Upstream(httpx.Response(503, headers={"Retry-After": str(hours * 3600)}))
    run(collect_once("artificialanalysis", upstream))
    entry = status(settings, "artificialanalysis", clock)
    when, kind = cadence.next_due("artificialanalysis", entry)
    assert kind == "regular" and when == T0 + timedelta(hours=hours)
    clock.advance(minutes=settings.interval_aa)
    assert cadence.due_kind("artificialanalysis", entry, clock()) is None  # regular time, deferred
    clock.now = when
    assert cadence.due_kind("artificialanalysis", entry, clock()) == "regular"
    # Server backoff holds after a failed retry too.
    failure = {"transient": True, "retry_after": T0 + timedelta(hours=hours)}
    assert cadence.retry_deadline("artificialanalysis", cadence.iso(T0), T0, failure, True)
    assert cadence.retry_deadline("artificialanalysis", cadence.iso(T0), T0, {"transient": True}, True) is None


@pytest.mark.parametrize(
    "answer, category",
    [
        (httpx.Response(200, text="<html>changed</html>"), "invalid_data"),
        (httpx.Response(403), "upstream"),
        (httpx.Response(429, headers={"Retry-After": "60"}), "upstream"),
        (httpx.Response(404), "upstream"),
    ],
)
def test_refusals_and_client_errors_get_no_early_retry(local, answer, category):
    settings, _ = local
    run(collect_once("aa-agents", Upstream(answer)))
    row = runs(settings, "aa-agents")[-1]
    assert row["error"] == category and row["retry_at"] is None
    assert not db.latest(settings.db_path, "aa-agents")[0]


def test_a_source_outside_the_rollout_and_an_archive_error_get_no_retry(local, monkeypatch):
    settings, _ = local
    run(collect_once("livenerf", Upstream(httpx.ReadTimeout("slow"))))
    assert runs(settings, "livenerf")[-1]["retry_at"] is None

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(db, "archive", broken)
    run(collect_once("aa-agents", Upstream(agents_ok())))
    row = runs(settings, "aa-agents")[-1]
    assert (row["error"], row["stage"], row["retry_at"]) == ("storage", "archive", None)


def test_a_retry_is_claimed_at_most_once(local):
    settings, clock = local
    run(collect_once("aa-agents", Upstream(httpx.ConnectError("refused"))))
    parent = runs(settings, "aa-agents")[-1]["id"]
    assert db.claim_retry(settings.db_path, "aa-agents", parent) is True
    assert db.claim_retry(settings.db_path, "aa-agents", parent) is False  # crash after claim: no repeat


def test_two_ticks_and_a_refresh_race_for_one_retry(local, monkeypatch):
    settings, clock = local
    run(collect_once("aa-agents", Upstream(httpx.ConnectError("refused"))))
    parent = runs(settings, "aa-agents")[-1]["id"]
    clock.advance(minutes=5)
    polled = []

    async def fake_collect(source, http, retry_of=None):
        polled.append((source, retry_of))
        await asyncio.sleep(0.01)
        db.log_run(settings.db_path, source, cadence.iso(clock()), True, False, 1, None, None, retry_of=retry_of)

    monkeypatch.setattr(scheduler, "collect_source", fake_collect)
    monkeypatch.setattr(collect, "collect_source", fake_collect)

    async def race():
        await asyncio.gather(scheduler.tick(), scheduler.tick(), collect.collect_all(["aa-agents"]))

    run(race())
    retries = [entry for entry in polled if entry == ("aa-agents", parent)]
    assert len(retries) == 1
    # Another source ran in the same round while the retry waited for its deadline.
    assert {source for source, _ in polled} >= {"copilot", "livenerf"}


def test_a_manual_run_consumes_a_pending_retry(local, monkeypatch):
    settings, clock = local
    run(collect_once("aa-agents", Upstream(httpx.ReadTimeout("slow"))))
    parent = runs(settings, "aa-agents")[-1]["id"]
    clock.advance(minutes=1)  # before the deadline: a manual run supersedes it
    monkeypatch.setattr(collect, "client", lambda: mock(Upstream(httpx.ReadTimeout("again"))))
    run(collect.collect_all(["aa-agents"]))
    manual = runs(settings, "aa-agents")[-1]
    assert manual["retry_of"] == parent and manual["retry_at"] is None  # no second retry
    assert runs(settings, "aa-agents")[0]["retry_at"] is None


def test_the_page_countdown_uses_the_scheduler_calculation(local):
    settings, clock = local
    clock.now = datetime.now(timezone.utc).replace(microsecond=0)
    run(collect_once("aa-agents", Upstream(httpx.ReadTimeout("slow"))))
    entry = db.source_status(settings.db_path)["aa-agents"]
    assert api._next_run("aa-agents", entry) == cadence.iso(clock() + timedelta(minutes=5))
    assert api._next_run("aa-agents", {}) is None


def test_a_manual_round_polls_exactly_the_live_sources(local, monkeypatch):
    from kvasir.collectors import MODULES

    polled = []

    async def fake_collect(source, http, retry_of=None):
        polled.append(source)
        return {"source": source, "ok": True}

    monkeypatch.setattr(collect, "collect_source", fake_collect)
    run(collect.collect_all())
    assert polled == list(MODULES)
