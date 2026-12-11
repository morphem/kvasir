"""The HTTP surface, served from an archive the test filled in."""

from conftest import fixture, september_board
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


def client() -> TestClient:
    seed()
    return TestClient(app)


def test_health_reports_every_source():
    response = client().get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    # AI Stupid Level is retired; the coding agent index and LiveNerf are polled like the others.
    assert set(body["sources"]) == {"artificialanalysis", "copilot", "aa-agents", "livenerf"}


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


def test_manual_refresh_cannot_be_leaned_on():
    from kvasir import api

    api._last_manual_refresh = 0.0
    with TestClient(app) as api_client:
        first = api_client.post("/api/refresh", params={"source": "nope"})
        assert first.status_code == 404          # unknown source, no cooldown spent
        api._last_manual_refresh = __import__("time").monotonic()
        blocked = api_client.post("/api/refresh")
        assert blocked.status_code == 429
        assert blocked.json()["detail"]["retry_after_s"] > 0


def test_the_page_itself_is_served():
    api = client()
    response = api.get("/")
    assert response.status_code == 200
    assert "Kvasir" in response.text
    assert response.headers.get("cache-control") == "no-cache"
    for asset in ("/style.css", "/app.js"):
        asset_response = api.get(asset)
        assert asset_response.status_code == 200
        assert asset_response.headers.get("cache-control") == "no-cache"


def test_the_run_history_job_has_its_own_clock_and_shows_its_age():
    """The sparklines froze once because this job ran daily while the score moved hourly."""
    from kvasir import scheduler
    from kvasir.collect import BACKFILL_SOURCE

    assert scheduler.interval_minutes(BACKFILL_SOURCE) == settings.interval_backfill
    assert settings.interval_backfill <= 12 * 60

    api = client()
    db.log_run(settings.db_path, BACKFILL_SOURCE, db.now_iso(), True, True, 22, None, None)
    body = api.get("/api/view").json()
    assert body["drift_history"]["last_run"]
    assert body["drift_history"]["interval_minutes"] == settings.interval_backfill


def test_a_backfill_that_is_overdue_is_scheduled_again():
    from kvasir import scheduler
    from kvasir.collect import BACKFILL_SOURCE

    stale = {"last_run": "2026-01-01T00:00:00+00:00"}
    assert scheduler.due(BACKFILL_SOURCE, {BACKFILL_SOURCE: stale}) is True
    assert scheduler.due(BACKFILL_SOURCE, {BACKFILL_SOURCE: {"last_run": db.now_iso()}}) is False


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


def test_the_api_key_survives_a_container_rebuild():
    """The key vanished once because it lived only in an env var one rebuild path sets."""
    import os
    import tempfile

    from kvasir.config import Settings, _secret

    data_dir = tempfile.mkdtemp(prefix="kvasir-secret-")
    assert _secret("KVASIR_STUPIDLEVEL_API_KEY", data_dir) == ""

    with open(os.path.join(data_dir, "secrets.env"), "w", encoding="utf-8") as handle:
        handle.write("# written by the deploy script\nKVASIR_STUPIDLEVEL_API_KEY=asl_live_file\n")
    assert _secret("KVASIR_STUPIDLEVEL_API_KEY", data_dir) == "asl_live_file"

    with open(os.path.join(data_dir, "stupidlevel_api_key.key"), "w", encoding="utf-8") as handle:
        handle.write("asl_live_bare\n")
    assert _secret("KVASIR_STUPIDLEVEL_API_KEY", data_dir) == "asl_live_bare"

    os.environ["KVASIR_STUPIDLEVEL_API_KEY"] = "asl_live_env"
    try:
        assert _secret("KVASIR_STUPIDLEVEL_API_KEY", data_dir) == "asl_live_env"
        assert Settings().stupidlevel_api_key == "asl_live_env"
    finally:
        del os.environ["KVASIR_STUPIDLEVEL_API_KEY"]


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

    async def fake_collect(source, http):
        polled.append(source)
        await asyncio.sleep(0.01)  # long enough for the other tick to queue on the lock
        db.log_run(local.db_path, source, db.now_iso(), True, False, 1, None, None)

    async def fake_backfill(http):
        polled.append("backfill")
        db.log_run(local.db_path, scheduler.BACKFILL_SOURCE, db.now_iso(), True, False, 1, None, None)

    monkeypatch.setattr(scheduler, "collect_source", fake_collect)
    monkeypatch.setattr(scheduler, "backfill_drift", fake_backfill)
    monkeypatch.setattr(scheduler, "capture_recommendation", lambda: False)

    async def both():
        await asyncio.gather(scheduler.tick(), scheduler.tick())

    asyncio.run(both())
    assert sorted(polled) == sorted(MODULES)


def test_a_retired_source_is_never_polled(monkeypatch):
    """An empty archive makes every source due; a retired one, and its backfill, stay silent."""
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

    async def fake_collect(source, http):
        polled.append(source)

    async def fake_backfill(http):
        polled.append(BACKFILL_SOURCE)

    monkeypatch.setattr(scheduler, "collect_source", fake_collect)
    monkeypatch.setattr(scheduler, "backfill_drift", fake_backfill)
    monkeypatch.setattr(scheduler, "capture_recommendation", lambda: False)
    asyncio.run(scheduler.tick())
    assert polled and not set(polled) & set(RETIRED_SOURCES)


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

    page = (pathlib.Path(__file__).parents[1] / "web" / "app.js").read_text(encoding="utf-8")
    panels = set(re.findall(r'\{ id: "([a-z]+)", label:', page))
    assert panels == changelog.PANELS
    for entry in changelog.CHANGELOG:
        assert entry["title"] and entry["items"]
        for item in entry["items"]:
            where = item.get("where")
            if where:
                assert where["panel"] in panels
                assert where.get("map", "cost") in changelog.MAPS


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
