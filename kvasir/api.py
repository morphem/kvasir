"""HTTP surface: one JSON payload for the page, plus the archive underneath it.

The board renders from one /api/view response. Verdicts, ladder, drift, prices, and source
status use the same reading.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from . import agents, cadence, changelog, db, edda, personal, recommend, scheduler
from .collect import (
    BACKFILL_SOURCE,
    DASHBOARD_SERIES,
    DRIFT_SERIES,
    capture_recommendation,
    collect_all,
)
from .collectors import (
    ARCHIVED_ON_PAGE,
    MODULES,
    RETIRED_SOURCES,
    SOURCE_LABELS,
    artificialanalysis,
    livenerf,
)
from .config import settings
from .naming import display_name

# The version is the changelog's newest entry: adding an entry is what makes a deploy new, and
# it is what the page compares against to decide whether to show "What's new".
__version__ = changelog.VERSION

log = logging.getLogger("kvasir")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

# In the container the package is installed into site-packages while the page stays at
# /app/web, so the location is explicit there and inferred from the repo layout locally.
# Manual collection is a courtesy to the owner, not a button on a shared page: three third
# party sites are on the other end of it. The page shows a countdown instead and this endpoint
# refuses to be leaned on.
MANUAL_REFRESH_COOLDOWN_S = 300
_last_manual_refresh = 0.0

WEB_DIR = os.environ.get("KVASIR_WEB_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init(settings.db_path)
    log.info("kvasir %s — data dir %s", __version__, settings.data_dir)

    # The verdict log must not wait for a poll: after a restart the page already has an
    # answer, so it goes to the archive now. Dedup makes a no-op free. Collection itself is the
    # scheduler's first tick, which runs at once — a cold container is useful within seconds,
    # and nothing is polled twice. (A separate boot catch-up used to race that tick.)
    if settings.autostart:
        capture_recommendation()
    app.state.tasks = [asyncio.create_task(scheduler.run_forever())] if settings.autostart else []
    try:
        yield
    finally:
        for task in app.state.tasks:
            task.cancel()


app = FastAPI(title="Kvasir", version=__version__, lifespan=lifespan)

# Allow Edda (production, lab preview, and local verification) to read live task runs via GET.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://edda.blinkneuron.eu", "https://lab.prawdzik.eu"],
    allow_origin_regex=r"^http://(127\.0\.0\.1|localhost)(:\d+)?$",
    allow_methods=["GET", "HEAD"],
    allow_headers=[],
    allow_credentials=False,
)


# The board is about 200 KB of JSON and is read again every five minutes; the proxy in front
# does not compress it.
app.add_middleware(GZipMiddleware, minimum_size=1024)


def _next_run(source: str, entry: dict | None) -> str | None:
    """When this source is due again — the page counts down to it. The scheduler's own
    calculation (`cadence.next_due`), so an early retry or a server's pause shows too."""
    when, _ = cadence.next_due(source, entry)
    return cadence.iso(when) if when else None


# Run-log fields that may leave the process. `db.source_status` already reduces errors to
# their public form; this list keeps its internals (run ids, retry deadlines) in SQLite.
PUBLIC_STATUS = (
    "last_run",
    "runs",
    "failures",
    "runs_7d",
    "failures_7d",
    "runs_30d",
    "failures_30d",
    "consecutive_failures",
    "last_success",
    "snapshots",
    "first_seen",
    "last_change",
    "failing",
    "last_error",
    "last_error_at",
    "error_category",
    "stage",
    "http_class",
)


def _public_status(entry: dict | None) -> dict:
    entry = entry or {}
    return {key: entry[key] for key in PUBLIC_STATUS if key in entry}


# Snapshot metadata the page may see. Everything else stays in SQLite: `folded` is the
# collector's own bookkeeping (hundreds of entries), and the hash and row id are internals.
PUBLIC_META = (
    "benchmark_version",
    "row_count",
    "priced_count",
    "named_count",
    "default_tier_rows",
    "off_board",
    "terminal_bench_label",
    "frontiercode_label",
    "credit_usd",
    "credit_usd_quote",
    "as_of",
    "components",
    "model",
    "license",
    "plan",
    "client",
    "default_model",
    "documents",
    "effort_extract",
    "captured_at",
)


def _public_meta(meta: dict) -> dict:
    return {key: meta[key] for key in PUBLIC_META if key in meta}


def _sources_block() -> dict:
    status = db.source_status(settings.db_path)
    out = {}
    for source, module in MODULES.items():
        _, meta = db.latest(settings.db_path, source)
        entry = status.get(source, {})
        interval = scheduler.interval_minutes(source)
        out[source] = {
            "label": SOURCE_LABELS.get(source, source),
            "url": getattr(module, "SITE_URL", module.URL),
            "api_url": module.URL,
            "interval_minutes": interval,
            "captured_at": meta.get("captured_at"),
            "last_run": entry.get("last_run"),
            "next_run": _next_run(source, entry),
            "retry_pending": cadence.next_due(source, entry)[1] == "retry",
            "last_change": entry.get("last_change"),
            "snapshots": entry.get("snapshots", 0),
            "runs": entry.get("runs", 0),
            "failures": entry.get("failures", 0),
            "runs_7d": entry.get("runs_7d", 0),
            "failures_7d": entry.get("failures_7d", 0),
            "runs_30d": entry.get("runs_30d", 0),
            "failures_30d": entry.get("failures_30d", 0),
            "consecutive_failures": entry.get("consecutive_failures", 0),
            "failing": bool(entry.get("failing")),
            "last_error": entry.get("last_error"),
            "error_category": entry.get("error_category"),
            "stage": entry.get("stage"),
            "http_class": entry.get("http_class"),
            "meta": _public_meta(meta),
        }
    # A retired source the page still quotes keeps its chip, as archived rather than failing:
    # it is not polled, so it has no next run and no error to show, only its last reading.
    for source, retired in ARCHIVED_ON_PAGE.items():
        _, meta = db.latest(settings.db_path, source)
        if not meta:
            continue
        entry = status.get(source, {})
        out[source] = {
            "label": SOURCE_LABELS.get(source, RETIRED_SOURCES.get(source, source)),
            "url": retired["url"],
            "retired": True,
            "retired_on": retired["retired_on"],
            "retired_reason": retired["reason"],
            "captured_at": meta.get("captured_at"),
            "last_change": entry.get("last_change"),
            "snapshots": entry.get("snapshots", 0),
            "failing": False,
        }
    return out


def _drift_until() -> str | None:
    """Where the drift window ends: now while the source is polled, its last point once retired."""
    if "stupidlevel" in RETIRED_SOURCES:
        return db.drift_last(settings.db_path, DRIFT_SERIES)
    return None


def _drift_block(ai_rows: list[dict]) -> list[dict]:
    """AI Stupid Level, enriched with what our own archive has seen move."""
    until = _drift_until()
    summary = db.drift_summary(settings.db_path, days=7, until=until)
    out = []
    for row in sorted(ai_rows, key=lambda r: -(r.get("score") or 0)):
        key = row["model_key"]
        moved = summary.get(key, {})
        series = db.drift_series(settings.db_path, key, DRIFT_SERIES, days=7, until=until)
        out.append(
            {
                "key": key,
                "label": display_name(key),
                "vendor": row.get("vendor"),
                "score": row.get("score"),
                "trend": row.get("trend"),
                "status": row.get("status"),
                "stale": row.get("is_stale"),
                "stale_hours": row.get("stale_hours"),
                "ci_low": row.get("ci_low"),
                "ci_high": row.get("ci_high"),
                "uses_reasoning_effort": row.get("uses_reasoning_effort"),
                "delta_7d": moved.get("delta"),
                "min_7d": moved.get("min"),
                "max_7d": moved.get("max"),
                "points": [[p["captured_at"], p["score"]] for p in series],
            }
        )
    return out


def _livenerf_block(rows: list[dict], meta: dict) -> dict | None:
    """LiveNerf's results table as one attributed line: the windows since launch week, and the
    latest one. A note beside the drift table — it vetoes nothing."""
    windows = sorted((row for row in rows if not row.get("baseline")), key=lambda r: r["window"])
    if not windows:
        return None
    latest = windows[-1]

    def points(value):
        return None if value is None else round(value * 100, 1)

    return {
        "model": meta.get("model"),
        "label": display_name(latest["model_key"]),
        "url": livenerf.SITE_URL,
        "license": meta.get("license") or livenerf.LICENSE,
        "captured_at": meta.get("captured_at"),
        "windows": len(windows),
        "no_change": sum(1 for row in windows if row.get("decision") == "no change"),
        "changes": [
            {"window": row["window"], "decision": row["decision"], "starts": row["starts"], "ends": row["ends"]}
            for row in windows
            if row.get("decision") != "no change"
        ],
        "latest": {
            "window": latest["window"],
            "days": latest.get("days"),
            "starts": latest["starts"],
            "ends": latest["ends"],
            "delta_pp": points(latest.get("delta")),
            "delta_se_pp": points(latest.get("delta_se")),
            "decision": latest.get("decision"),
        },
    }


@app.get("/api/health")
def health():
    status = db.source_status(settings.db_path)
    healthy = all(
        (status.get(source, {}).get("snapshots") or 0) > 0 for source in MODULES
    )
    return {
        "ok": healthy,
        "version": __version__,
        "sources": {s: _public_status(status.get(s)) for s in MODULES},
    }


LENSES = ("organisation", "personal")


def _paused(lens: str, pause: str | None) -> frozenset[str]:
    """The plans a Personal reader paused for the session, validated. 400 on anything else."""
    if pause is None:
        return frozenset()
    if lens != "personal":
        raise HTTPException(400, "pause applies to the personal lens only")
    ids = [part for part in pause.split(",") if part]
    unknown = sorted(set(ids) - set(personal.PLAN_IDS))
    if unknown:
        raise HTTPException(400, f"unknown plan: {', '.join(unknown)}")
    return frozenset(ids)


def _plan_states() -> list[dict]:
    status = db.source_status(settings.db_path)
    readings = {}
    for plan in personal.PLANS:
        rows, meta = db.latest(settings.db_path, plan["source"])
        readings[plan["source"]] = (rows, meta, status.get(plan["source"], {}))
    return personal.plan_states(readings)


def _shared(payload: dict, aa_meta: dict, ai_rows: list[dict]) -> dict:
    """What both lenses show the same way: sources, archive, benchmark versions, drift notes."""
    payload["livenerf"] = _livenerf_block(*db.latest(settings.db_path, "livenerf"))
    payload["edda_cards"] = edda.CARDS
    payload.update(
        {
            "version": __version__,
            "generated_at": db.now_iso(),
            "benchmark_version": aa_meta.get("benchmark_version"),
            "benchmark_history": db.benchmark_versions(settings.db_path, "artificialanalysis"),
            "terminal_bench_label": aa_meta.get("terminal_bench_label", "Terminal-Bench"),
            "frontiercode_label": aa_meta.get("frontiercode_label", artificialanalysis.FRONTIERCODE_LABEL),
            "sources": _sources_block(),
            "drift": _drift_block(ai_rows),
            "archive": db.archive_stats(settings.db_path),
            "drift_history": {
                **_public_status(db.source_status(settings.db_path).get(BACKFILL_SOURCE)),
                # Legacy metadata: the archived job's cadence. Nothing polls on it any more.
                "interval_minutes": settings.interval_backfill,
                "retired": BACKFILL_SOURCE in RETIRED_SOURCES,
                "last_point": db.drift_last(settings.db_path, DRIFT_SERIES),
            },
        }
    )
    return payload


def _personal_view(show_all: bool, paused: frozenset[str]) -> dict:
    """The Personal lens: three subscriptions, Option C roles, no Copilot credit anywhere.

    Built from the complete AA snapshot; it reads no Copilot row and writes no verdict log.
    """
    aa_rows, aa_meta = db.latest(settings.db_path, "artificialanalysis")
    ai_rows, _ = db.latest(settings.db_path, "stupidlevel")
    states = _plan_states()
    payload = personal.build(
        aa_rows, states, paused, show_all=show_all, frontiercode_label=aa_meta.get("frontiercode_label")
    )
    from .catalog import TASKS, TIER_BY_ID, TIERS

    payload.update(
        {
            "patience": [{"id": pid, **p} for pid, p in recommend.budget.PATIENCE.items()],
            "default_patience": settings.default_patience
            if settings.default_patience in recommend.budget.PATIENCE
            else recommend.budget.DEFAULT_PATIENCE,
            "tiers": TIERS,
            "tasks": [
                {**task, "tier_name": TIER_BY_ID[task["tier"]]["name"], "accent": TIER_BY_ID[task["tier"]]["accent"]}
                for task in TASKS
            ],
            "drift_live": recommend.DRIFT_LIVE,
            "drift_trusted": False,
        }
    )
    ag_rows, ag_meta = db.latest(settings.db_path, "aa-agents")
    agents.annotate({"personal": payload["plans_by_patience"]}, ag_rows, None)
    payload["coding_agents"] = agents.block(
        ag_rows,
        ag_meta,
        db.benchmark_versions(settings.db_path, "aa-agents"),
        None,
        [],
        None,
        show_all=show_all,
        reason_of=personal.reason_for(states, paused),
    )
    payload["showing_all"] = show_all
    _shared(payload, aa_meta, ai_rows)
    # The Copilot chip stays (it is a source on this page), without its credit rate.
    for source in payload["sources"].values():
        for key in ("credit_usd", "credit_usd_quote"):
            source.get("meta", {}).pop(key, None)
    payload["ready"] = bool(aa_rows)
    return payload


@app.get("/api/view")
def view(
    all: bool = Query(False, description="include models hidden by configuration"),
    lens: str = Query("organisation", description="organisation (default) or personal"),
    pause: str | None = Query(None, description="personal only: comma-separated plan ids to leave out"),
):
    if lens not in LENSES:
        raise HTTPException(400, "unknown lens")
    paused = _paused(lens, pause)
    if lens == "personal":
        return _personal_view(all, paused)
    aa_rows, aa_meta = db.latest(settings.db_path, "artificialanalysis")
    ai_rows, _ = db.latest(settings.db_path, "stupidlevel")
    cp_rows, cp_meta = db.latest(settings.db_path, "copilot")
    payload = recommend.build(
        aa_rows,
        ai_rows,
        cp_rows,
        settings,
        settings.disabled_models,
        credit_usd=cp_meta.get("credit_usd"),
        show_all=all,
        frontiercode_label=aa_meta.get("frontiercode_label"),
    )
    # The coding agent index is context: it annotates each pick and fills its own tab, and never
    # moves one.
    ag_rows, ag_meta = db.latest(settings.db_path, "aa-agents")
    agents.annotate(payload["plans"], ag_rows, payload["credit_usd"])
    # What Copilot sells, read as the board reads it: the default price tier only (a long-context
    # tier is a variant, not another model). None while the list has never been read.
    sold = (
        {row["model_key"] for row in cp_rows if (row.get("tier") or "Default").lower().startswith("default")}
        if cp_rows
        else None
    )
    payload["coding_agents"] = agents.block(
        ag_rows,
        ag_meta,
        db.benchmark_versions(settings.db_path, "aa-agents"),
        sold,
        settings.disabled_models,
        payload["credit_usd"],
        show_all=all,
    )
    payload["credit_usd_quote"] = cp_meta.get("credit_usd_quote")
    payload["disabled_by_config"] = settings.disabled_models
    payload["showing_all"] = all
    _shared(payload, aa_meta, ai_rows)
    # Only the polled sources decide readiness: a retired one never arrives again.
    payload["ready"] = bool(aa_rows and cp_rows)
    payload["lens"] = "organisation"
    # Which models a Personal plan includes, for the "open it in Personal" offer on a model
    # this board does not show. Keys only: the organisation's picks never read them.
    states = _plan_states()
    payload["personal_keys"] = sorted(
        personal.confirmed_keys({state["source"]: state["rows"] for state in states})
    )
    return payload


@app.get("/api/changelog")
def changelog_entries():
    """Every release, newest first, in the words the page shows them."""
    return {"version": __version__, "entries": changelog.CHANGELOG}


@app.get("/api/drift/{model_key}")
def drift(model_key: str, days: int = Query(14, ge=1, le=365), series: str = DRIFT_SERIES):
    if series not in (DRIFT_SERIES, DASHBOARD_SERIES):
        raise HTTPException(400, "unknown series")
    return {
        "model_key": model_key,
        "series": series,
        "points": db.drift_series(settings.db_path, model_key, series, days, until=_drift_until()),
    }


@app.get("/api/recommendations")
def recommendations(days: int = Query(365, ge=1, le=3650)):
    """Every distinct verdict the page has shown in the window — its own change log."""
    return {"days": days, "points": db.recommendation_history(settings.db_path, days)}


@app.get("/api/history")
def history(
    source: str,
    model: str,
    effort: str | None = None,
    days: int = Query(90, ge=1, le=3650),
    harness: str | None = None,
):
    if source not in MODULES and source not in RETIRED_SOURCES:
        raise HTTPException(404, "unknown source")
    return {
        "source": source,
        "model_key": model,
        "effort": effort,
        "harness": harness,
        "points": db.history(settings.db_path, source, model, effort, days, harness),
    }


def _operator(authorization: str | None, refresh_token: str | None) -> bool:
    """Does the request carry the operator token? Never true while no token is configured."""
    expected = settings.refresh_token
    if not expected:
        return False
    offered = refresh_token or ""
    if not offered and authorization and authorization.lower().startswith("bearer "):
        offered = authorization[7:].strip()
    return bool(offered) and hmac.compare_digest(offered.encode(), expected.encode())


@app.post("/api/refresh")
async def refresh(
    source: str | None = None,
    authorization: str | None = Header(None),
    x_refresh_token: str | None = Header(None),
):
    """Collect now. Operator only and rate limited.

    The scheduler already keeps everything current; this exists for the moment after a
    deploy when waiting an hour to see the page populated is silly. The page is public and
    four third-party sites are on the other end of a collection round, so the route needs the
    operator token (`KVASIR_REFRESH_TOKEN`, or `refresh_token.key` under /data) as
    `Authorization: Bearer <token>` or `X-Refresh-Token`. Without a configured token it is off.
    Each result carries only the public failure fields (`failures.public_error`).
    """
    global _last_manual_refresh
    if not _operator(authorization, x_refresh_token):
        raise HTTPException(403, detail={"error": "refresh requires an operator token"})
    if source and source not in MODULES:
        raise HTTPException(404, "unknown source")
    waited = time.monotonic() - _last_manual_refresh
    if waited < MANUAL_REFRESH_COOLDOWN_S:
        raise HTTPException(
            429,
            detail={
                "error": "collection was run recently",
                "retry_after_s": int(MANUAL_REFRESH_COOLDOWN_S - waited),
            },
        )
    _last_manual_refresh = time.monotonic()
    return {"results": await collect_all([source] if source else None)}


class _WebFiles(StaticFiles):
    """Always revalidate static assets so a deploy never pairs new HTML with stale CSS or JS."""

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        if response.status_code < 400:
            response.headers.setdefault("Cache-Control", "no-cache")
        return response


app.mount("/", _WebFiles(directory=WEB_DIR, html=True), name="web")
