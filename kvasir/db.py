"""Storage — an append-only archive of what each source said, and when.

The invariant this file exists to protect: **a number the page ever displayed can be
found again later.** The page is a weather report; the database is the climate record.

Shape:
  source_run   every poll attempt, successful or not — this is the honesty log
  snapshot     one archived reading per source, written only when the content changed
  observation  the rows of a snapshot, one per (model, effort)

Deduplication is by content hash, so polling AI Stupid Level hourly for a week does not
write 168 identical copies — it writes the handful of readings where something actually
moved, which is exactly the history worth charting.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

from .failures import public_error

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshot (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  source       TEXT NOT NULL,
  captured_at  TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  meta_json    TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS snapshot_source_time ON snapshot(source, captured_at DESC);

CREATE TABLE IF NOT EXISTS observation (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  snapshot_id INTEGER NOT NULL REFERENCES snapshot(id) ON DELETE CASCADE,
  source      TEXT NOT NULL,
  captured_at TEXT NOT NULL,
  model_key   TEXT NOT NULL,
  effort      TEXT NOT NULL DEFAULT 'default',
  score       REAL,
  cost_uusd   INTEGER,
  data_json   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS observation_snapshot ON observation(snapshot_id);
CREATE INDEX IF NOT EXISTS observation_model ON observation(source, model_key, effort, captured_at);

CREATE TABLE IF NOT EXISTS source_run (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  source      TEXT NOT NULL,
  started_at  TEXT NOT NULL,
  finished_at TEXT,
  ok          INTEGER NOT NULL DEFAULT 0,
  changed     INTEGER NOT NULL DEFAULT 0,
  row_count   INTEGER NOT NULL DEFAULT 0,
  error       TEXT,
  snapshot_id INTEGER REFERENCES snapshot(id)
);
CREATE INDEX IF NOT EXISTS source_run_time ON source_run(source, started_at DESC);

-- Drift as a time series, keyed by the *source's* timestamp so polling more often than
-- the source re-scores cannot inflate it. `series` keeps measurements apart:
--   aisl-run        individual benchmark runs, as published by AI Stupid Level
--   aisl-dashboard  the smoothed score the site shows, as archived by us
CREATE TABLE IF NOT EXISTS drift_history (
  model_key   TEXT NOT NULL,
  series      TEXT NOT NULL,
  captured_at TEXT NOT NULL,
  score       REAL NOT NULL,
  PRIMARY KEY (model_key, series, captured_at)
) WITHOUT ROWID;

-- The page's own verdicts. A recommendation is a number the page displayed, so it belongs
-- in this archive like any other reading; deduplicated by content hash like the sources,
-- so a quiet week writes nothing and every row is a decision that actually moved.
CREATE TABLE IF NOT EXISTS recommendation (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  captured_at  TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS recommendation_time ON recommendation(captured_at DESC);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# Columns added to source_run after it shipped: nullable, so a row written by an older build
# (or by an older build still running during a deploy) stays valid. A null stage on an old
# failure means "unknown"; history is never rewritten.
RUN_COLUMNS = (
    ("stage", "TEXT"),
    ("http_class", "INTEGER"),
    ("retry_at", "TEXT"),
    ("retry_of", "INTEGER"),
)


def init(db_path: str) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
    _migrate(db_path)


def _migrate(db_path: str) -> None:
    """Add missing source_run columns, inside one write transaction. Safe to run any number of
    times, and by two processes at once: the column list is read under the write lock."""
    conn = connect(db_path)
    conn.isolation_level = None
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            have = {row["name"] for row in conn.execute("PRAGMA table_info(source_run)")}
            for name, kind in RUN_COLUMNS:
                if name not in have:
                    conn.execute(f"ALTER TABLE source_run ADD COLUMN {name} {kind}")
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()


def payload_hash(rows: list[dict]) -> str:
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def archive(db_path: str, source: str, rows: list[dict], meta: dict) -> tuple[int | None, bool]:
    """Store a reading. Returns (snapshot_id, changed).

    An unchanged reading is not stored again — the previous snapshot still describes the
    present, and the run log records that we checked.
    """
    digest = payload_hash(rows)
    captured_at = now_iso()
    with connect(db_path) as conn:
        previous = conn.execute(
            "SELECT id, payload_hash, meta_json FROM snapshot WHERE source=? ORDER BY id DESC LIMIT 1",
            (source,),
        ).fetchone()
        if previous and previous["payload_hash"] == digest and not _version_moved(
            previous["meta_json"], meta
        ):
            # Same reading, so no new snapshot — but metadata we learned to extract since the
            # last write (a benchmark version the parser could not read before, the AI-credit
            # rate) must not be stuck in the past just because the numbers held still.
            fresh_meta = json.dumps(meta, default=str)
            if fresh_meta != previous["meta_json"]:
                conn.execute(
                    "UPDATE snapshot SET meta_json=? WHERE id=?", (fresh_meta, previous["id"])
                )
            return previous["id"], False

        cursor = conn.execute(
            "INSERT INTO snapshot(source, captured_at, payload_hash, meta_json) VALUES (?,?,?,?)",
            (source, captured_at, digest, json.dumps(meta, default=str)),
        )
        snapshot_id = cursor.lastrowid
        conn.executemany(
            """INSERT INTO observation
               (snapshot_id, source, captured_at, model_key, effort, score, cost_uusd, data_json)
               VALUES (?,?,?,?,?,?,?,?)""",
            [
                (
                    snapshot_id,
                    source,
                    captured_at,
                    row.get("model_key", ""),
                    row.get("effort", "default"),
                    row.get("score"),
                    row.get("cost_uusd"),
                    json.dumps(row, default=str),
                )
                for row in rows
            ],
        )
        return snapshot_id, True


def _version_moved(previous_meta_json: str, meta: dict) -> bool:
    """Did a known benchmark version change to another known one?

    Then identical rows are still a new reading: rewriting the old snapshot's version in place
    would relabel points already shown under the old one. A version learned for the first time
    (previously missing) is metadata enrichment, and stays in place.
    """
    try:
        before = (json.loads(previous_meta_json or "{}") or {}).get("benchmark_version")
    except json.JSONDecodeError:
        return False
    after = meta.get("benchmark_version")
    return bool(before) and bool(after) and str(before) != str(after)


def archive_recommendation(db_path: str, payload: dict) -> tuple[int | None, bool]:
    """Store the verdict. Only when the decision itself moved.

    Same contract as `archive`: an unchanged reading is not stored again, because the
    previous row still describes the present — this table is the answer to "what did the
    page recommend and when", not a diary of how often someone opened it.
    """
    digest = payload_hash([payload])
    with connect(db_path) as conn:
        previous = conn.execute(
            "SELECT id, payload_hash FROM recommendation ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if previous and previous["payload_hash"] == digest:
            return previous["id"], False
        cursor = conn.execute(
            "INSERT INTO recommendation(captured_at, payload_hash, payload_json) VALUES (?,?,?)",
            (now_iso(), digest, json.dumps(payload, default=str)),
        )
        return cursor.lastrowid, True


def recommendation_history(db_path: str, days: int = 365) -> list[dict]:
    """Every distinct verdict of the window, oldest first.

    Ordered by id, not by timestamp: two decisions inside one second share a
    `captured_at`, and the insertion order is the true chronology.
    """
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    with connect(db_path) as conn:
        rows = conn.execute(
            """SELECT captured_at, payload_json FROM recommendation
               WHERE captured_at>=? ORDER BY id""",
            (since,),
        ).fetchall()
    return [{"captured_at": row["captured_at"], **json.loads(row["payload_json"])} for row in rows]


def log_run(
    db_path: str,
    source: str,
    started_at: str,
    ok: bool,
    changed: bool,
    row_count: int,
    error: str | None,
    snapshot_id: int | None,
    *,
    stage: str | None = None,
    http_class: int | None = None,
    retry_at: str | None = None,
    retry_of: int | None = None,
    finished_at: str | None = None,
) -> int:
    """Record one completed attempt. `error` is a closed category code (`failures.CATEGORIES`)."""
    with connect(db_path) as conn:
        cursor = conn.execute(
            """INSERT INTO source_run
               (source, started_at, finished_at, ok, changed, row_count, error, snapshot_id,
                stage, http_class, retry_at, retry_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                source,
                started_at,
                finished_at or now_iso(),
                int(ok),
                int(changed),
                row_count,
                error,
                snapshot_id,
                stage,
                http_class,
                retry_at,
                retry_of,
            ),
        )
        return cursor.lastrowid


def claim_retry(db_path: str, source: str, parent_id: int) -> bool:
    """Take the pending retry of `parent_id`, at most once.

    The deadline is cleared only while `parent_id` is still the newest run of its source and
    still holds one, in one write transaction: of two ticks, or a tick and a manual refresh,
    exactly one wins. A crash after the claim loses the extra attempt but never repeats it.
    """
    conn = connect(db_path)
    conn.isolation_level = None
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cursor = conn.execute(
                """UPDATE source_run SET retry_at=NULL
                   WHERE id=? AND source=? AND retry_at IS NOT NULL
                     AND id=(SELECT MAX(id) FROM source_run WHERE source=?)""",
                (parent_id, source, source),
            )
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        return cursor.rowcount == 1
    finally:
        conn.close()


def latest(db_path: str, source: str) -> tuple[list[dict], dict]:
    """Rows of the newest archived snapshot for a source, plus its metadata."""
    with connect(db_path) as conn:
        snapshot = conn.execute(
            "SELECT * FROM snapshot WHERE source=? ORDER BY id DESC LIMIT 1", (source,)
        ).fetchone()
        if not snapshot:
            return [], {}
        rows = conn.execute(
            "SELECT data_json FROM observation WHERE snapshot_id=? ORDER BY id", (snapshot["id"],)
        ).fetchall()
        meta = json.loads(snapshot["meta_json"])
        meta.update(
            {
                "captured_at": snapshot["captured_at"],
                "snapshot_id": snapshot["id"],
                "payload_hash": snapshot["payload_hash"][:12],
            }
        )
        return [json.loads(row["data_json"]) for row in rows], meta


def history(
    db_path: str,
    source: str,
    model_key: str,
    effort: str | None = None,
    days: int = 30,
    harness: str | None = None,
) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    # The benchmark version rides along: two readings a week apart can be on two different
    # scales, and a chart that does not know this draws a cliff and calls it a trend.
    # A coding agent reading is one per harness, so its rows carry the harness and can be
    # narrowed to one: two harnesses at one effort are two series, not one noisy line.
    query = """SELECT o.captured_at, o.effort, o.score, o.cost_uusd,
                      json_extract(o.data_json, '$.harness') AS harness,
                      json_extract(s.meta_json, '$.benchmark_version') AS benchmark_version
               FROM observation o JOIN snapshot s ON s.id = o.snapshot_id
               WHERE o.source=? AND o.model_key=? AND o.captured_at>=?"""
    params: list = [source, model_key, since]
    if effort:
        query += " AND o.effort=?"
        params.append(effort)
    if harness:
        query += " AND json_extract(o.data_json, '$.harness')=?"
        params.append(harness)
    query += " ORDER BY o.captured_at"
    with connect(db_path) as conn:
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def store_drift_points(db_path: str, model_key: str, series: str, points: list[dict]) -> int:
    """Idempotent insert — re-running a backfill costs nothing and changes nothing."""
    if not points:
        return 0
    with connect(db_path) as conn:
        before = conn.total_changes
        conn.executemany(
            """INSERT OR IGNORE INTO drift_history(model_key, series, captured_at, score)
               VALUES (?,?,?,?)""",
            [(model_key, series, point["captured_at"], float(point["score"])) for point in points],
        )
        return conn.total_changes - before


def _window_start(days: int, until: str | None) -> str:
    """The start of a window of `days` that ends now, or at `until` (an archived source's last
    reading: its window stays where its data is instead of sliding past it into nothing)."""
    end = datetime.now(timezone.utc)
    if until:
        end = datetime.fromisoformat(until.replace("Z", "+00:00"))
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
    return (end - timedelta(days=days)).isoformat(timespec="seconds")


def drift_last(db_path: str, series: str = "aisl-run") -> str | None:
    """The newest point of a drift series, or None when the series is empty."""
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT MAX(captured_at) AS last FROM drift_history WHERE series=?", (series,)
        ).fetchone()
    return row["last"] if row else None


def drift_series(
    db_path: str, model_key: str, series: str = "aisl-run", days: int = 14, until: str | None = None
) -> list[dict]:
    since = _window_start(days, until)
    with connect(db_path) as conn:
        rows = conn.execute(
            """SELECT captured_at, score FROM drift_history
               WHERE model_key=? AND series=? AND captured_at>=? ORDER BY captured_at""",
            (model_key, series, since),
        ).fetchall()
    return [dict(row) for row in rows]


def drift_summary(db_path: str, days: int = 7, until: str | None = None) -> dict[str, dict]:
    """How far a model moved across the window — the "80 yesterday, 67 today" number.

    Individual benchmark runs swing wildly (a model sitting at 73 produces single runs from
    62 to 91), so comparing the literal first and last point measures noise, not drift.
    The delta compares the mean of the first fifth of the window against the mean of the
    last fifth, which is small enough to stay responsive and wide enough to stop one bad
    run from inventing a trend.
    """
    since = _window_start(days, until)
    series: dict[str, list[float]] = {}
    stamps: dict[str, tuple[str, str]] = {}
    with connect(db_path) as conn:
        rows = conn.execute(
            """SELECT model_key, captured_at, score FROM drift_history
               WHERE series='aisl-run' AND captured_at>=? ORDER BY model_key, captured_at""",
            (since,),
        ).fetchall()
    for row in rows:
        series.setdefault(row["model_key"], []).append(row["score"])
        first_at = stamps.get(row["model_key"], (row["captured_at"], row["captured_at"]))[0]
        stamps[row["model_key"]] = (first_at, row["captured_at"])

    out: dict[str, dict] = {}
    for model_key, scores in series.items():
        window = max(1, len(scores) // 5)
        head = sum(scores[:window]) / window
        tail = sum(scores[-window:]) / window
        out[model_key] = {
            "first": scores[0],
            "last": scores[-1],
            "first_at": stamps[model_key][0],
            "last_at": stamps[model_key][1],
            "points": len(scores),
            "min": min(scores),
            "max": max(scores),
            "delta": round(tail - head, 1),
        }
    return out


def benchmark_versions(db_path: str, source: str = "artificialanalysis") -> list[dict]:
    """Which benchmark version produced which stretch of the archive.

    A benchmark that re-baselines is not the same measurement afterwards: CursorBench 4.0
    put the top score 19 points below 3.2's and re-ran a third of the models, and the
    Artificial Analysis Intelligence Index is versioned the same way (v4.3 in September 2026). Without this
    timeline the archive silently mixes two scales, and the page cannot explain why the
    board shrank overnight.
    """
    with connect(db_path) as conn:
        rows = conn.execute(
            """SELECT json_extract(meta_json, '$.benchmark_version') AS version,
                      MIN(captured_at) AS first_seen,
                      MAX(captured_at) AS last_seen,
                      COUNT(*) AS snapshots
               FROM snapshot WHERE source=? AND version IS NOT NULL AND version != ''
               GROUP BY version ORDER BY first_seen""",
            (source,),
        ).fetchall()
    return [dict(row) for row in rows]


def source_status(db_path: str, now: datetime | None = None) -> dict[str, dict]:
    """What the UI shows in the freshness strip: last check, last change, last error.

    `last_run` is the newest attempt, failed or not. Failure counts come lifetime and for the
    rolling 7 and 30 UTC days (lower bound inclusive, retries included in both counts). The
    error is only ever the public form from `failures.public_error`, for old rows too.
    """
    now = now or datetime.now(timezone.utc)
    since_7d = (now - timedelta(days=7)).isoformat(timespec="seconds")
    since_30d = (now - timedelta(days=30)).isoformat(timespec="seconds")
    out: dict[str, dict] = {}
    with connect(db_path) as conn:
        for row in conn.execute(
            """SELECT source,
                      MAX(started_at) AS last_run,
                      SUM(CASE WHEN ok=0 THEN 1 ELSE 0 END) AS failures,
                      COUNT(*) AS runs,
                      SUM(CASE WHEN started_at>=? THEN 1 ELSE 0 END) AS runs_7d,
                      SUM(CASE WHEN started_at>=? AND ok=0 THEN 1 ELSE 0 END) AS failures_7d,
                      SUM(CASE WHEN started_at>=? THEN 1 ELSE 0 END) AS runs_30d,
                      SUM(CASE WHEN started_at>=? AND ok=0 THEN 1 ELSE 0 END) AS failures_30d,
                      MAX(CASE WHEN ok=1 THEN started_at END) AS last_success
               FROM source_run GROUP BY source""",
            (since_7d, since_7d, since_30d, since_30d),
        ):
            out[row["source"]] = {
                "last_run": row["last_run"],
                "runs": row["runs"],
                "failures": row["failures"],
                "runs_7d": row["runs_7d"],
                "failures_7d": row["failures_7d"],
                "runs_30d": row["runs_30d"],
                "failures_30d": row["failures_30d"],
                "last_success": row["last_success"],
                "consecutive_failures": 0,
            }
        # The streak is every failure after the newest success, by id: two runs inside one
        # second share a timestamp, and insertion order is the true chronology.
        for row in conn.execute(
            """SELECT r.source, COUNT(*) AS streak FROM source_run r
               WHERE r.ok=0 AND r.id > COALESCE(
                   (SELECT MAX(s.id) FROM source_run s WHERE s.source=r.source AND s.ok=1), 0)
               GROUP BY r.source"""
        ):
            out[row["source"]]["consecutive_failures"] = row["streak"]
        for row in conn.execute(
            """SELECT source, COUNT(*) AS snapshots, MIN(captured_at) AS first_seen,
                      MAX(captured_at) AS last_change
               FROM snapshot GROUP BY source"""
        ):
            entry = out.setdefault(row["source"], {})
            entry.update(
                {
                    "snapshots": row["snapshots"],
                    "first_seen": row["first_seen"],
                    "last_change": row["last_change"],
                }
            )
        # "Has failed before" and "is failing now" are different facts, and the page acts on
        # the second one. Reading the newest run per source keeps a healed source from
        # wearing a warning banner about an outage it has already recovered from.
        for row in conn.execute(
            """SELECT id, source, ok, error, started_at, finished_at, stage, http_class,
                      retry_at, retry_of
               FROM source_run
               WHERE id IN (SELECT MAX(id) FROM source_run GROUP BY source)"""
        ):
            entry = out.setdefault(row["source"], {})
            entry["failing"] = not row["ok"]
            entry["last_run_id"] = row["id"]
            entry["last_finished_at"] = row["finished_at"]
            entry["retry_of"] = row["retry_of"]
            entry["retry_at"] = row["retry_at"]
            if not row["ok"]:
                entry.update(public_error(row["error"], row["stage"], row["http_class"]))
                entry["last_error_at"] = row["started_at"]
    return out


def archive_stats(db_path: str) -> dict:
    with connect(db_path) as conn:
        snapshots = conn.execute("SELECT COUNT(*) AS n FROM snapshot").fetchone()["n"]
        observations = conn.execute("SELECT COUNT(*) AS n FROM observation").fetchone()["n"]
        recommendations = conn.execute(
            "SELECT COUNT(*) AS n FROM recommendation"
        ).fetchone()["n"]
        first = conn.execute("SELECT MIN(captured_at) AS t FROM snapshot").fetchone()["t"]
    size = os.path.getsize(db_path) if os.path.exists(db_path) else 0
    return {
        "snapshots": snapshots,
        "observations": observations,
        "recommendations": recommendations,
        "since": first,
        "db_bytes": size,
    }
