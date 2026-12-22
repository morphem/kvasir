"""The HTTP surface, served from an archive the test filled in."""

from conftest import fixture, plan_readings, september_board
from fastapi.testclient import TestClient

from kvasir import db
from kvasir.api import app
from kvasir.collectors import aa_agents, artificialanalysis, copilot, livenerf, stupidlevel
from kvasir.config import settings


def seed():
    """Fill the archive the way a real collection round would — snapshot plus run log."""
    db.init(settings.db_path)
    for module, name in (
        (artificialanalysis, None),
        (copilot, "copilot-models-and-pricing.html"),
        (stupidlevel, "stupidlevel-scores.json"),
        (aa_agents, "artificialanalysis-coding-agents.html"),
        (livenerf, "livenerf-readme.md"),
    ):
        rows, meta = module.parse(fixture(name)) if name else september_board()
        started = db.now_iso()
        snapshot_id, changed = db.archive(settings.db_path, module.SOURCE, rows, meta)
        db.log_run(
            settings.db_path, module.SOURCE, started, True, changed, len(rows), None, snapshot_id
        )
    for module, rows, meta in plan_readings():
        started = db.now_iso()
        snapshot_id, changed = db.archive(settings.db_path, module.SOURCE, rows, meta)
        db.log_run(
            settings.db_path, module.SOURCE, started, True, changed, len(rows), None, snapshot_id
        )


def client() -> TestClient:
    seed()
    return TestClient(app)


def test_health_reports_every_source():
    response = client().get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    # AI Stupid Level is retired; the coding agent index, LiveNerf and the three Personal plan
    # sources are polled like the others.
    assert set(body["sources"]) == {
        "artificialanalysis", "copilot", "aa-agents", "livenerf",
        "plan-chatgpt-plus", "plan-claude-pro", "plan-google-ai-pro",
    }


def test_view_is_one_consistent_payload():
    body = client().get("/api/view").json()
    assert body["ready"] is True
    assert body["benchmark_version"] == "4.3"
    assert body["terminal_bench_label"] == "Terminal-Bench"
    assert body["frontiercode_label"] == "FrontierCode-AA 2.0"
    assert all(candidate["frontiercode"] is None for candidate in body["candidates"])
    assert set(body["plans"]) == {"basic", "heavy", "power"}
    assert body["default_patience"] in {p["id"] for p in body["patience"]}
    assert body["tasks"] and body["ladder"] and body["drift"]
    assert body["archive"]["snapshots"] >= 3
    for source in body["sources"].values():
        assert source["url"].startswith("https://")
        assert source["failing"] is False  # the page reads health from the payload, not a guess
        if not source.get("retired"):
            assert source["interval_minutes"] > 0


def test_frontiercode_reaches_candidates_and_picks_without_changing_plans():
    api = client()
    source = artificialanalysis.SOURCE
    rows, meta = db.latest(settings.db_path, source)
    for row in rows:
        row.pop("frontiercode", None)
        row.update(terminal_bench=60.0, automation_bench=50.0)
    db.archive(settings.db_path, source, rows, meta)
    baseline = api.get("/api/view").json()

    scores = {}
    for row in rows:
        if row["score"] is not None:
            row["frontiercode"] = round(100 - row["score"], 1)
            scores[row["model_key"], row["effort"]] = row["frontiercode"]
    db.archive(settings.db_path, source, rows, {
        **meta,
        "terminal_bench_label": "Terminal-Bench 4.1",
        "frontiercode_label": "FrontierCode-AA 2.0",
    })
    body = api.get("/api/view").json()
    assert body["terminal_bench_label"] == "Terminal-Bench 4.1"
    assert body["frontiercode_label"] == "FrontierCode-AA 2.0"
    for candidate in body["candidates"]:
        assert candidate["frontiercode"] == scores[candidate["key"], candidate["effort"]]

    roles_with_picks = set()
    for tier, by_patience in body["plans"].items():
        for patience, plan in by_patience.items():
            for role, slot in plan["roles"].items():
                pick = slot.get("pick")
                if pick is None:
                    continue
                roles_with_picks.add(role)
                assert pick.pop("frontiercode") == scores[pick["key"], pick["effort"]]
                previous = baseline["plans"][tier][patience]["roles"][role]["pick"]
                assert previous.pop("frontiercode") is None
                # The coding alternative is context read from the pick, never part of it.
                if role == "worker":
                    assert baseline["plans"][tier][patience]["roles"][role].pop(
                        "coding_alternative"
                    )["status"] in {"unscored", "unversioned"}
                    assert slot.pop("coding_alternative")["status"] in {"found", "none"}
    assert roles_with_picks == {"architect", "worker", "subagent"}
    assert body["plans"] == baseline["plans"]
    assert body["ladder"] == baseline["ladder"]


def test_a_retired_source_reads_as_archived_not_failing():
    """AI Stupid Level went paid-only on 2026-11-26: the page keeps its last reading, says when
    and why it stopped, and never shows it as a failing or due source."""
    body = client().get("/api/view").json()
    aisl = body["sources"]["stupidlevel"]
    assert aisl["retired"] is True
    assert aisl["retired_on"] == "2026-11-26"
    assert "paid-only" in aisl["retired_reason"]
    assert aisl["captured_at"]
    assert aisl["failing"] is False
    assert "next_run" not in aisl and "last_error" not in aisl
    assert body["drift"]  # the archive stays readable
    assert body["drift_trusted"] is False and body["drift_live"] is False
    assert body["drift_history"]["retired"] is True


def test_unavailable_models_can_be_shown_on_demand():
    api = client()
    default_view = api.get("/api/view").json()
    everything = api.get("/api/view", params={"all": True}).json()
    assert len(everything["candidates"]) > len(default_view["candidates"])
    assert everything["showing_all"] is True
    assert everything["excluded"] == []


def test_the_default_board_only_holds_models_we_can_start():
    """The verdict must never name a model nobody here can run — it reads as advice."""
    body = client().get("/api/view").json()
    for candidate in body["candidates"]:
        assert candidate["copilot"], f"{candidate['label']} is not sold by Copilot"
        assert candidate["available"] is True
    for by_patience in body["plans"].values():
        for role in (r for plan in by_patience.values() for r in plan["roles"].values()):
            if role.get("pick"):
                assert role["pick"]["copilot"], f"{role['pick']['label']} cannot be started here"
    for candidate in body["excluded"]:
        assert candidate["unavailable_reason"] in {"not in Copilot", "not enabled for us"}


def test_view_says_when_each_source_is_due_again():
    """The page counts down instead of offering a button that hits three foreign sites."""
    body = client().get("/api/view").json()
    for source in body["sources"].values():
        if source.get("retired"):
            continue  # not polled, so never due
        assert source["next_run"] > source["last_run"]


def _with_token(monkeypatch, token: str):
    import dataclasses

    from kvasir import api

    monkeypatch.setattr(api, "settings", dataclasses.replace(api.settings, refresh_token=token))
    return api


def test_manual_refresh_needs_an_operator_token(monkeypatch):
    """The page is public; a collection round reads four third-party sites."""
    api = _with_token(monkeypatch, "")
    api._last_manual_refresh = 0.0
    with TestClient(app) as api_client:
        # No token configured: the route is off, whatever the caller sends.
        for headers in ({}, {"Authorization": "Bearer "}, {"X-Refresh-Token": ""}):
            refused = api_client.post("/api/refresh", headers=headers)
            assert refused.status_code == 403
            assert refused.json()["detail"] == {"error": "refresh requires an operator token"}
        _with_token(monkeypatch, "s3cret")
        for headers in ({}, {"Authorization": "Bearer wrong"}, {"X-Refresh-Token": "s3cre"}):
            assert api_client.post("/api/refresh", headers=headers).status_code == 403
        assert api._last_manual_refresh == 0.0  # a refused call spends no cooldown


def test_manual_refresh_runs_for_the_operator_and_cannot_be_leaned_on(monkeypatch):
    api = _with_token(monkeypatch, "s3cret")
    calls = []

    async def collect_all(sources=None):
        calls.append(sources)
        return {"ok": True}

    monkeypatch.setattr(api, "collect_all", collect_all)
    api._last_manual_refresh = 0.0
    with TestClient(app) as api_client:
        unknown = api_client.post("/api/refresh", params={"source": "nope"}, headers={"X-Refresh-Token": "s3cret"})
        assert unknown.status_code == 404          # unknown source, no cooldown spent
        ok = api_client.post("/api/refresh", headers={"Authorization": "Bearer s3cret"})
        assert ok.status_code == 200 and ok.json() == {"results": {"ok": True}}
        assert calls == [None]
        blocked = api_client.post("/api/refresh", headers={"X-Refresh-Token": "s3cret"})
        assert blocked.status_code == 429
        assert blocked.json()["detail"]["retry_after_s"] > 0
        api._last_manual_refresh = 0.0
        assert api_client.post("/api/refresh", headers={"X-Refresh-Token": "s3cret"}).status_code == 200


def test_the_view_publishes_only_public_source_metadata():
    api_client = client()
    rows, meta = september_board()
    db.archive(settings.db_path, artificialanalysis.SOURCE, rows, {**meta, "folded": {"slug": {"model_key": "x"}}})
    assert "folded" in db.latest(settings.db_path, artificialanalysis.SOURCE)[1]  # kept in SQLite
    sources = api_client.get("/api/view").json()["sources"]
    for source in sources.values():
        assert not {"folded", "payload_hash", "snapshot_id"} & set(source.get("meta") or {})
    assert sources["artificialanalysis"]["meta"]["benchmark_version"] == "4.3"
    assert sources["copilot"]["meta"]["credit_usd"] == 0.01


def test_a_board_without_copilot_recommends_nothing(monkeypatch, tmp_path):
    """Cold start: Artificial Analysis and the agent index are in, Copilot's list is not."""
    import dataclasses

    from kvasir import api

    monkeypatch.setattr(api, "settings", dataclasses.replace(settings, data_dir=str(tmp_path)))
    path = api.settings.db_path
    db.init(path)
    db.archive(path, artificialanalysis.SOURCE, *september_board())
    db.archive(path, aa_agents.SOURCE, *aa_agents.parse(fixture("artificialanalysis-coding-agents.html")))
    with TestClient(app) as api_client:
        body = api_client.get("/api/view").json()
    assert body["ready"] is False and body["pending"] is True
    assert body["candidates"] == [] and body["market"]
    for by_patience in body["plans"].values():
        for plan in by_patience.values():
            assert all(slot["pick"] is None for slot in plan["roles"].values())
    assert body["coding_agents"]["top"] is None
    assert body["coding_agents"]["availability_known"] is False
    assert body["sources"]["artificialanalysis"]["snapshots"] == 1


def test_the_coding_agents_tab_reads_copilot_default_tier_only(monkeypatch, tmp_path):
    """A model sold only under a long-context price tier is not a model we can start."""
    import dataclasses

    from kvasir import api

    monkeypatch.setattr(api, "settings", dataclasses.replace(settings, data_dir=str(tmp_path)))
    path = api.settings.db_path
    db.init(path)
    agent_rows, agent_meta = aa_agents.parse(fixture("artificialanalysis-coding-agents.html"))
    db.archive(path, artificialanalysis.SOURCE, *september_board())
    db.archive(path, aa_agents.SOURCE, agent_rows, agent_meta)
    named = [r for r in agent_rows if r["identified"] and r["score"] is not None]
    top = max(named, key=lambda r: r["score"])
    others = sorted({r["model_key"] for r in named} - {top["model_key"]})
    db.archive(path, copilot.SOURCE, [
        {"model_key": top["model_key"], "effort": "default", "tier": "Long context (>200K)"},
        *({"model_key": key, "effort": "default", "tier": "Default"} for key in others),
    ], {})
    with TestClient(app) as api_client:
        block = api_client.get("/api/view").json()["coding_agents"]
    assert block["top"]["key"] != top["model_key"]
    assert all(row["key"] != top["model_key"] for row in block["rows"])


def test_history_names_the_effort_of_every_point():
    points = client().get(
        "/api/history", params={"source": "artificialanalysis", "model": "opus-5.5"}
    ).json()["points"]
    assert points and all(point["effort"] for point in points)
    assert len({point["effort"] for point in points}) > 1


def test_the_page_itself_is_served():
    import pathlib

    api = client()
    response = api.get("/")
    assert response.status_code == 200
    assert "Kvasir" in response.text
    assert response.headers.get("cache-control") == "no-cache"
    modules = sorted(p.name for p in (pathlib.Path(__file__).parents[1] / "web" / "js").glob("*.js"))
    assert modules
    for asset in ("/style.css", "/app.js", *(f"/js/{name}" for name in modules)):
        asset_response = api.get(asset)
        assert asset_response.status_code == 200, asset
        assert asset_response.headers.get("cache-control") == "no-cache", asset
        if asset.endswith(".js"):
            assert "javascript" in asset_response.headers.get("content-type", ""), asset


def test_the_archived_run_history_job_keeps_its_metadata():
    """Nothing polls the AI Stupid Level run history any more; its last run and cadence stay
    readable as legacy metadata, and no scheduler entry is left for it."""
    from kvasir import scheduler
    from kvasir.collect import BACKFILL_SOURCE

    assert scheduler.interval_minutes(BACKFILL_SOURCE) == 720  # the generic default, unused
    api = client()
    db.log_run(settings.db_path, BACKFILL_SOURCE, db.now_iso(), True, True, 22, None, None)
    body = api.get("/api/view").json()
    assert body["drift_history"]["last_run"]
    assert body["drift_history"]["interval_minutes"] == settings.interval_backfill == 360
    assert body["drift_history"]["retired"] is True


def test_the_interval_override_reaches_the_scheduler(monkeypatch):
    import importlib

    from kvasir import cadence, config

    monkeypatch.setenv("KVASIR_INTERVAL_AA", "45")
    local = importlib.reload(config).Settings()
    importlib.reload(config)  # leave the module as the other tests found it
    monkeypatch.setattr(cadence, "settings", local)
    assert cadence.interval_minutes("artificialanalysis") == 45


def test_a_live_source_that_is_overdue_is_due():
    from kvasir import scheduler

    stale = {"last_run": "2026-01-01T00:00:00+00:00"}
    for source in ("artificialanalysis", "copilot", "aa-agents", "livenerf"):
        assert scheduler.due(source, {source: stale}) is True
        assert scheduler.due(source, {source: {"last_run": db.now_iso()}}) is False
        assert scheduler.due(source, {}) is True  # never run: due at once


def test_recommendations_are_served_from_the_archive():
    from kvasir import recommend

    api = client()
    assert api.get("/api/recommendations").json()["points"] == []  # nothing captured yet
    assert recommend.capture(settings.db_path, settings) is True
    body = api.get("/api/recommendations").json()
    assert len(body["points"]) == 1
    plans = body["points"][0]["plans"]
    assert set(plans) == {"basic", "heavy", "power"}
    for by_patience in plans.values():
        for roles in by_patience.values():
            assert set(roles) == {"architect", "worker", "subagent"}
            for role, pick in roles.items():
                if role == "subagent" and pick is None:
                    continue  # the fixture board predates the agentic evaluations
                assert pick["key"] and pick["effort"]


def test_the_refresh_token_survives_a_container_rebuild():
    """A secret vanished once because it lived only in an env var one rebuild path sets.
    Precedence: environment, then refresh_token.key, then secrets.env in the data volume."""
    import os
    import tempfile

    from kvasir.config import Settings, _secret

    data_dir = tempfile.mkdtemp(prefix="kvasir-secret-")
    assert _secret("KVASIR_REFRESH_TOKEN", data_dir) == ""

    with open(os.path.join(data_dir, "secrets.env"), "w", encoding="utf-8") as handle:
        handle.write("# written by hand\nOTHER=x\nKVASIR_REFRESH_TOKEN='tok_file'\n")
    assert _secret("KVASIR_REFRESH_TOKEN", data_dir) == "tok_file"

    with open(os.path.join(data_dir, "refresh_token.key"), "w", encoding="utf-8") as handle:
        handle.write("tok_bare\n")
    assert _secret("KVASIR_REFRESH_TOKEN", data_dir) == "tok_bare"

    os.environ["KVASIR_REFRESH_TOKEN"] = "tok_env"
    try:
        assert _secret("KVASIR_REFRESH_TOKEN", data_dir) == "tok_env"
        assert Settings().refresh_token == "tok_env"
    finally:
        del os.environ["KVASIR_REFRESH_TOKEN"]


def test_two_ticks_at_once_poll_each_source_once(monkeypatch):
    """Boot used to poll every source twice: a tick that waited for another collection then
    collected the list it had decided on before waiting. "Due" is decided under the lock now."""
    import asyncio
    import tempfile

    from kvasir import scheduler
    from kvasir.collectors import MODULES
    from kvasir.config import Settings

    local = Settings(data_dir=tempfile.mkdtemp(prefix="kvasir-tick-"))
    db.init(local.db_path)
    monkeypatch.setattr(scheduler, "settings", local)
    polled = []

    async def fake_collect(source, http, retry_of=None):
        polled.append(source)
        await asyncio.sleep(0.01)  # long enough for the other tick to queue on the lock
        db.log_run(local.db_path, source, db.now_iso(), True, False, 1, None, None)

    monkeypatch.setattr(scheduler, "collect_source", fake_collect)
    monkeypatch.setattr(scheduler, "capture_recommendation", lambda: False)

    async def both():
        await asyncio.gather(scheduler.tick(), scheduler.tick())

    asyncio.run(both())
    assert sorted(polled) == sorted(MODULES)


def test_a_retired_source_is_never_polled(monkeypatch):
    """An empty archive makes every source due; a retired one stays silent."""
    import asyncio
    import tempfile

    from kvasir import scheduler
    from kvasir.collect import BACKFILL_SOURCE
    from kvasir.collectors import MODULES, RETIRED_SOURCES
    from kvasir.config import Settings

    assert "stupidlevel" in RETIRED_SOURCES and BACKFILL_SOURCE in RETIRED_SOURCES
    assert not set(RETIRED_SOURCES) & set(MODULES)

    local = Settings(data_dir=tempfile.mkdtemp(prefix="kvasir-retired-"))
    db.init(local.db_path)
    monkeypatch.setattr(scheduler, "settings", local)
    polled = []

    async def fake_collect(source, http, retry_of=None):
        polled.append(source)

    monkeypatch.setattr(scheduler, "collect_source", fake_collect)
    monkeypatch.setattr(scheduler, "capture_recommendation", lambda: False)
    asyncio.run(scheduler.tick())
    assert sorted(polled) == sorted(MODULES)
    assert not set(polled) & set(RETIRED_SOURCES)


def test_the_changelog_names_the_version_and_only_real_places():
    """The version is the newest entry; every "show me" opens a tab and a chart that exist."""
    import pathlib
    import re

    from kvasir import changelog

    body = client().get("/api/changelog").json()
    assert body["version"] == changelog.VERSION == body["entries"][0]["version"]
    assert client().get("/api/view").json()["version"] == changelog.VERSION

    versions = [entry["version"] for entry in changelog.CHANGELOG]
    assert len(versions) == len(set(versions))
    dates = [entry["date"] for entry in changelog.CHANGELOG]
    assert dates == sorted(dates, reverse=True)

    nav = (pathlib.Path(__file__).parents[1] / "web" / "js" / "navigation.js").read_text(encoding="utf-8")
    panels = set(re.findall(r'\{ id: "([a-z]+)", label:', nav))
    assert panels == changelog.PANELS
    for entry in changelog.CHANGELOG:
        assert entry["title"] and entry["items"]
        for item in entry["items"]:
            where = item.get("where")
            if where:
                assert where["panel"] in panels | set(changelog.LEGACY_PANELS)
                assert where.get("map", "cost") in changelog.MAPS
    # The page redirects every legacy panel id to the panel that holds it now.
    legacy = dict(re.findall(r'^  ([a-z]+): \{ panel: "([a-z]+)"', nav, re.M))
    assert legacy == changelog.LEGACY_PANELS
    assert set(legacy.values()) <= panels
    # The newest entry points only at the current panels.
    for item in changelog.CHANGELOG[0]["items"]:
        if item.get("where"):
            assert item["where"]["panel"] in panels


def test_the_coding_agents_tab_shows_only_named_rows_we_can_start():
    """Every row has a model and an effort; by default only models we can start, each at its
    best harness, plus Copilot's own harness; the full board opens every named row."""
    api = client()
    body = api.get("/api/view").json()
    agents = body["coding_agents"]
    assert agents["benchmark_version"] == "2.1"
    assert agents["rows"] and len(agents["rows"]) == agents["default_count"]
    for row in agents["rows"]:
        assert row["effort"] in {"low", "medium", "high", "xhigh", "max"} and row["effort_label"]
        assert row["available"] is True and row["shown_by_default"] is True
    variants = [(r["key"], r["effort"]) for r in agents["rows"] if not r["copilot_harness"]]
    assert len(variants) == len(set(variants))  # one best harness per variant
    top = agents["top"]
    assert top["score"] == max(r["score"] for r in agents["rows"]) and top["effort_label"]
    assert len(agents["unidentified"]) == 6
    assert all(name not in {r["label"] for r in agents["rows"]} for name in agents["unidentified"])

    everything = api.get("/api/view", params={"all": True}).json()["coding_agents"]
    assert len(everything["rows"]) == everything["named_count"] == 62
    assert {r["unavailable_reason"] for r in everything["rows"]} >= {"not in Copilot", "not enabled for us"}


def test_every_card_names_its_coding_agent_run_or_its_absence_and_no_pick_moves():
    from kvasir import recommend

    body = client().get("/api/view").json()
    aa_rows, _ = db.latest(settings.db_path, "artificialanalysis")
    cp_rows, cp_meta = db.latest(settings.db_path, "copilot")
    plain = recommend.build(
        aa_rows, [], cp_rows, settings, settings.disabled_models, cp_meta.get("credit_usd")
    )
    for tier, by_patience in body["plans"].items():
        for patience, plan in by_patience.items():
            for role, slot in plan["roles"].items():
                expected = plain["plans"][tier][patience]["roles"][role].get("pick")
                assert (slot.get("pick") or {}).get("label") == (expected or {}).get("label")
                if not slot.get("pick"):
                    continue
                run = slot["agent_run"]
                if run["exact"]:
                    assert (run["key"], run["effort"]) == (slot["pick"]["key"], slot["pick"]["effort"])
                elif run["run"]:
                    assert run["key"] == slot["pick"]["key"] and run["effort"] != slot["pick"]["effort"]
                    assert run["asked_effort"] == slot["pick"]["effort"]
                else:
                    assert "score" not in run  # absent is absent, never estimated
                if run.get("score") is not None:
                    assert run["effort_label"] and run["harness_label"]


def test_a_card_line_names_the_nearest_measured_effort_of_the_same_model():
    from kvasir import agents

    rows, _ = aa_agents.parse(fixture("artificialanalysis-coding-agents.html"))
    # Opus 5.5 ran only at Max, in Claude Code.
    run = agents.agent_run(rows, "opus-5.5", "medium", 0.01)
    assert run["exact"] is False and run["run"] is True
    assert (run["effort"], run["harness_label"], run["score"]) == ("max", "Claude Code", 58.2)
    assert run["per_run_credits"] == 1261.3 and run["wall_minutes"] == 65.3
    # GPT-6.2 Sol ran at every effort, in Codex.
    exact = agents.agent_run(rows, "gpt-6.2-sol", "high", 0.01)
    assert exact["exact"] is True and (exact["score"], exact["per_run_credits"]) == (47.5, 76.4)
    # A model never run: named as absent, with no number.
    assert agents.agent_run(rows, "gemini-3.8-flash", "high", 0.01) == {
        "exact": False, "run": False, "asked_effort": "high", "asked_effort_label": "High",
    }


def test_the_harness_spread_names_copilots_own_harness():
    spread = client().get("/api/view").json()["coding_agents"]["harness_spread"]
    assert spread["label"] == "GPT-6 Luna · Max"
    assert (spread["min"], spread["max"], spread["harnesses"]) == (17.2, 25.9, 13)
    assert (spread["copilot_label"], spread["copilot_score"], spread["copilot_rank"]) == ("Copilot CLI", 21.1, 10)


def test_livenerf_is_one_attributed_line_and_vetoes_nothing():
    body = client().get("/api/view").json()
    live = body["livenerf"]
    assert live["label"] == "Opus 5.5" and live["license"] == "MIT"
    assert live["url"].startswith("https://github.com/")
    assert (live["windows"], live["no_change"], live["changes"]) == (5, 5, [])
    assert live["latest"]["window"] == 5
    assert (live["latest"]["delta_pp"], live["latest"]["delta_se_pp"]) == (3.1, 2.4)
    assert (live["latest"]["starts"], live["latest"]["ends"]) == ("2026-11-13", "2026-11-22")


def test_coding_agent_history_is_one_series_per_harness():
    points = client().get(
        "/api/history",
        params={"source": "aa-agents", "model": "gpt-6-luna", "effort": "max", "harness": "copilot-cli"},
    ).json()["points"]
    assert len(points) == 1
    assert points[0]["harness"] == "copilot-cli" and points[0]["benchmark_version"] == "2.1"


def test_the_archived_drift_stays_readable_and_moves_no_pick():
    """Both archived series and the snapshot history read back after the polling was removed;
    an extreme archived drift reading changes no pick, because the veto is off."""
    from kvasir import recommend
    from kvasir.collect import DASHBOARD_SERIES, DRIFT_SERIES

    api = client()
    before = api.get("/api/view").json()["plans"]
    rows, _ = db.latest(settings.db_path, "stupidlevel")
    key = rows[0]["model_key"]
    stamp = db.now_iso()
    for series, score in ((DRIFT_SERIES, 1.0), (DASHBOARD_SERIES, 99.0)):
        db.store_drift_points(settings.db_path, key, series, [{"captured_at": stamp, "score": score}])
    assert recommend.DRIFT_LIVE is False
    run_points = api.get(f"/api/drift/{key}", params={"series": DRIFT_SERIES}).json()["points"]
    dash_points = api.get(f"/api/drift/{key}", params={"series": DASHBOARD_SERIES}).json()["points"]
    assert [p["score"] for p in run_points if p["captured_at"] == stamp] == [1.0]
    assert [p["score"] for p in dash_points if p["captured_at"] == stamp] == [99.0]  # never merged
    history = api.get("/api/history", params={"source": "stupidlevel", "model": key, "days": 3650}).json()
    assert history["points"]
    body = api.get("/api/view").json()
    assert body["drift_live"] is False and body["sources"]["stupidlevel"]["retired"] is True
    assert body["plans"] == before


def test_cors_allows_edda_and_blocks_other_origins():
    api = client()
    for origin in ("https://edda.blinkneuron.eu", "https://lab.prawdzik.eu", "http://127.0.0.1:4173"):
        response = api.get("/api/view", params={"all": "true"}, headers={"Origin": origin})
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == origin

    denied = api.get("/api/view", headers={"Origin": "https://example.invalid"})
    assert denied.status_code == 200
    assert "access-control-allow-origin" not in denied.headers


def test_the_board_travels_compressed():
    response = client().get("/api/view", headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    assert "Accept-Encoding" in response.headers["vary"]
    assert response.json()["candidates"]
