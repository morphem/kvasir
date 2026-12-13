"""Parser tests against saved copies of the real pages.

These are the regression net for the one failure mode that matters: a source changes shape
and the parser keeps returning plausible-looking numbers.
"""

import json

import httpx
import pytest
from conftest import fixture

from kvasir.collectors import aa_agents, artificialanalysis, copilot, livenerf, stupidlevel

AA_BOARD = "artificialanalysis-leaderboard.html"
AA_VARIANT = "artificialanalysis-variant-page.html"
# A model page from September 2026, when every page carried every variant. Its records have the
# shape a variant page still has, so it tests _row() on 665 of them.
AA_RECORDS = "artificialanalysis-model-page.html"


def _rsc_script(chunk: str) -> str:
    return f"<script>self.__next_f.push([1,{json.dumps(chunk)}])</script>"


def aa_variant(slug: str) -> dict:
    return artificialanalysis.parse_variant(fixture(AA_RECORDS), slug)[0]


def aa_known(board: list[dict]) -> dict[str, dict]:
    """An archive that knows every variant, as a run after the first one has it."""
    return {
        entry["slug"]: {
            "model_key": entry["slug"],
            "effort": "default",
            "vendor": "",
            "released": "",
            "source_slug": entry["slug"],
            "output_tokens": None,
            "task_seconds": 60.0,
            **artificialanalysis._measured(entry),
        }
        for entry in board
    }


def test_artificialanalysis_reads_the_whole_leaderboard():
    """The leaderboard carries every variant — not just the top twenty of a chart."""
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    assert len(board) == 697
    priced = [entry for entry in board if entry.get("intelligenceIndexCostPerTask") is not None]
    assert len(priced) == 185
    # A priced score is a measured one; estimates are for variants nobody ran the index on.
    assert not any(entry.get("intelligenceIndexIsEstimated") for entry in priced)


def test_artificialanalysis_reads_the_current_initial_models_prop():
    """The live page moved the same complete table into its client component props."""
    raw = fixture(AA_BOARD).replace('{\\"models\\":[', '{\\"initialModels\\":[')
    board = artificialanalysis.parse_board(raw)
    assert len(board) == 697
    assert sum(e.get("intelligenceIndexCostPerTask") is not None for e in board) == 185


def test_artificialanalysis_reads_a_variant_page():
    row, version = artificialanalysis.parse_variant(fixture(AA_VARIANT), "claude-haiku-5-5-low")
    assert version == "4.3.2"
    assert (row["model_key"], row["effort"]) == ("haiku-5.5", "low")
    assert row["cost_uusd"] == 24_459
    assert row["task_seconds"] == 62.4
    assert row["released"] == "2026-10-07"
    assert (row["tokens_per_second"], row["first_answer_seconds"]) == (175.2, 9.5)
    assert row["frontiercode"] is None


@pytest.mark.parametrize("history", ["", "Intelligence Index v4.1 "])
def test_artificialanalysis_reads_the_full_current_version(history):
    raw = history + fixture(AA_VARIANT).replace("Intelligence Index v4.3.2", "Intelligence Index v5.0.2")
    _, version = artificialanalysis.parse_variant(raw, "claude-haiku-5-5-low")
    assert version == "5.0.2"
    assert artificialanalysis.parse_release(raw)[1] == "5.0.2"


def test_artificialanalysis_reads_a_slug_with_dots_and_capitals():
    """Eight slugs on the board are not lowercase kebab; each must still find its record."""
    raw = fixture(AA_VARIANT).replace("claude-haiku-5-5-low", "QwQ-0.6b-Preview")
    row, _ = artificialanalysis.parse_variant(raw, "QwQ-0.6b-Preview")
    assert row["source_slug"] == "QwQ-0.6b-Preview"


def test_artificialanalysis_leaderboard_numbers_match_the_variant_page():
    """Numbers come from the leaderboard, identity and clock from the page: same runs, same digits."""
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    entry = next(entry for entry in board if entry["slug"] == "claude-haiku-5-5-low")
    row, _ = artificialanalysis.parse_variant(fixture(AA_VARIANT), "claude-haiku-5-5-low")
    measured = artificialanalysis._measured(entry)
    assert measured == {key: row[key] for key in measured}


def test_artificialanalysis_reads_a_page_only_when_the_archive_cannot_answer():
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    entry = next(entry for entry in board if entry["slug"] == "claude-haiku-5-5-low")
    row, _ = artificialanalysis.parse_variant(fixture(AA_VARIANT), "claude-haiku-5-5-low")
    assert artificialanalysis.needs_page(entry, None)  # never seen
    assert not artificialanalysis.needs_page(entry, row)  # nothing moved
    assert artificialanalysis.needs_page(entry, dict(row, cost_uusd=1))  # re-run: a new clock
    assert artificialanalysis.needs_page(entry, dict(row, task_seconds=None))  # priced, untimed
    assert not artificialanalysis.needs_page(entry, None, folded=True)
    unpriced = next(e for e in board if e.get("intelligenceIndexCostPerTask") is None)
    assert not artificialanalysis.needs_page(unpriced, {"score": -1, "cost_uusd": None})


def test_artificialanalysis_merge_takes_numbers_from_the_board_and_time_from_the_page():
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    known = aa_known(board)
    row, _ = artificialanalysis.parse_variant(fixture(AA_VARIANT), "claude-haiku-5-5-low")
    known.pop("claude-haiku-5-5-low")
    rows, meta = artificialanalysis.merge(
        board, known, {}, {"claude-haiku-5-5-low": row}, "4.3"
    )
    haiku = next(r for r in rows if r["source_slug"] == "claude-haiku-5-5-low")
    assert haiku == row
    assert meta["benchmark_version"] == "4.3"
    assert meta["row_count"] == len(rows) == 697


def test_artificialanalysis_merge_folds_variants_and_remembers_the_losers():
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    known = aa_known(board)
    known["claude-haiku-5-5-low"]["model_key"] = known["claude-haiku-5-5"]["model_key"]
    rows, meta = artificialanalysis.merge(board, known, {}, {}, "4.3")
    assert len({(r["model_key"], r["effort"]) for r in rows}) == len(rows) == 696
    assert set(meta["folded"]) == {"claude-haiku-5-5-low"}
    # The next run knows the loser without its page, and folds it again.
    known.pop("claude-haiku-5-5-low")
    again, _ = artificialanalysis.merge(board, known, meta["folded"], {}, "4.3")
    assert len(again) == 696


def test_artificialanalysis_merge_refuses_a_variant_it_cannot_identify():
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    known = aa_known(board)
    known.pop("claude-haiku-5-5-low")
    with pytest.raises(ValueError):
        artificialanalysis.merge(board, known, {}, {}, "4.3")


def test_artificialanalysis_keeps_effort_per_row():
    opus = {e: aa_variant(f"claude-opus-5-5-{e}") for e in ("low", "medium", "high", "xhigh")}
    opus["max"] = aa_variant("claude-opus-5-5")
    assert {effort: row["effort"] for effort, row in opus.items()} == {e: e for e in opus}
    assert {row["model_key"] for row in opus.values()} == {"opus-5.5"}
    assert opus["max"]["score"] == 57.6
    assert opus["max"]["cost_uusd"] == 5_982_012
    assert opus["high"]["first_answer_seconds"] == 12.7
    assert opus["high"]["tokens_per_second"] == 84.6
    assert opus["max"]["tokens_per_second"] is None  # not timed yet: absent, never zero
    # Time per task is published in seconds; their chart shows minutes (Opus 5.5 High: 4.4).
    assert opus["high"]["task_seconds"] == 266.4
    assert opus["max"]["task_seconds"] is None


def test_artificialanalysis_money_is_integer_micro_dollars():
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    rows, _ = artificialanalysis.merge(board, aa_known(board), {}, {}, "4.3")
    priced = [row for row in rows if row["cost_uusd"] is not None]
    assert priced and all(isinstance(row["cost_uusd"], int) for row in priced)


def test_artificialanalysis_keeps_an_unpriced_release_unpriced():
    """GPT-6 was timed and scored on release day, but not priced — never invent the price."""
    luna = [aa_variant(slug) for slug in ("gpt-6-luna-xhigh", "gpt-6-luna-medium")]
    assert all(row["cost_uusd"] is None for row in luna)
    assert all(row["score"] is not None for row in luna)


def test_artificialanalysis_gives_non_reasoning_modes_no_effort():
    assert aa_variant("claude-sonnet-5-non-reasoning")["effort"] == "default"


def test_artificialanalysis_refuses_a_half_read_page():
    """A payload that lost most of its records must fail, not return a plausible subset."""
    raw = fixture(AA_BOARD)
    cut = raw[: len(raw) // 5] + '"])</script></body></html>'
    with pytest.raises(ValueError):
        artificialanalysis.parse_board(cut)
    with pytest.raises(ValueError):
        artificialanalysis.parse_board("<html><body>Intelligence Index v4.3</body></html>")
    with pytest.raises(ValueError):
        artificialanalysis.parse_variant(fixture(AA_VARIANT), "claude-opus-5-5")


def test_copilot_prices_are_integer_micro_dollars():
    rows, _ = copilot.parse(fixture("copilot-models-and-pricing.html"))
    opus = next(r for r in rows if r["model_key"] == "opus-5.5")
    assert opus["input_uusd"] == 4_000_000
    assert opus["output_uusd"] == 20_000_000
    assert opus["category"] == "Powerful"
    assert all(isinstance(r["input_uusd"], int) for r in rows if r["input_uusd"] is not None)


def test_copilot_drops_footnote_markers_from_model_names():
    rows, _ = copilot.parse(fixture("copilot-models-and-pricing.html"))
    keys = {row["model_key"] for row in rows}
    assert "gemini-3.6-flash" in keys
    assert not any(key.endswith("flash1") for key in keys)


def test_copilot_keeps_long_context_tiers_apart():
    rows, _ = copilot.parse(fixture("copilot-models-and-pricing.html"))
    sol = [r for r in rows if r["model_key"] == "gpt-5.6-sol"]
    assert {r["tier"] for r in sol} == {"Default", "Long context"}


def test_stupidlevel_reads_scores_and_trends():
    rows, meta = stupidlevel.parse(fixture("stupidlevel-scores.json"))
    assert meta["row_count"] == len(rows) == 22
    sonnet = next(r for r in rows if r["model_key"] == "sonnet-4.6")
    assert sonnet["score"] == 67
    assert sonnet["trend"] in {"up", "down", "stable"}
    assert sonnet["source_id"]  # needed to pull that model's history


def test_stupidlevel_rejects_a_failed_response():
    with pytest.raises(ValueError):
        stupidlevel.parse('{"success": false, "data": []}')


def test_stupidlevel_says_what_a_401_means():
    """The source went key-only in September; the run log must say that in words."""
    import asyncio

    class Response:
        status_code = 401
        text = '{"error": "api_key_required"}'

    class Client:
        def __init__(self):
            self.headers_seen = None

        async def get(self, url, headers=None):
            self.headers_seen = headers
            return Response()

    with pytest.raises(PermissionError) as failure:
        asyncio.run(stupidlevel.fetch(Client()))
    assert "API key" in str(failure.value)
    assert "KVASIR_STUPIDLEVEL_API_KEY" in str(failure.value)


def test_stupidlevel_uses_the_v1_endpoint_when_a_key_is_set(monkeypatch):
    import asyncio

    from kvasir.config import Settings

    # Settings is frozen, and the collector reads the module singleton at call time.
    monkeypatch.setattr("kvasir.config.settings", Settings(stupidlevel_api_key="asl_live_test"))

    class Response:
        status_code = 200
        text = None

        def raise_for_status(self):
            pass

    calls = {}

    class Client:
        async def get(self, url, headers=None):
            calls["url"] = url
            calls["headers"] = headers or {}
            response = Response()
            response.text = open(
                "tests/fixtures/stupidlevel-scores.json", encoding="utf-8"
            ).read()
            return response

    rows, _ = asyncio.run(stupidlevel.fetch(Client()))
    assert calls["url"] == stupidlevel.URL_V1
    assert calls["headers"]["Authorization"] == "Bearer asl_live_test"
    assert rows


def test_a_model_we_can_buy_is_read_from_its_page_when_the_table_drops_it():
    """Since 14 November 2026 the table lists only current releases; Gemini 3.8 Flash fell off
    it while Copilot still sold it. Its archived page is read instead — shortest slug."""
    archived = [
        {"model_key": "gemini-3.8-flash", "source_slug": "gemini-3-8-flash-low"},
        {"model_key": "gemini-3.8-flash", "source_slug": "gemini-3-8-flash"},
        {"model_key": "old-thing", "source_slug": "old-thing"},
        {"model_key": "opus-5.5", "source_slug": "claude-opus-5-5"},
    ]
    rows = [{"model_key": "opus-5.5"}]
    sold = {"gemini-3.8-flash", "opus-5.5", "never-scored"}
    assert artificialanalysis.off_board(rows, sold, archived) == {"gemini-3.8-flash": "gemini-3-8-flash"}


def test_artificialanalysis_reads_terminal_bench_4_1_and_never_4_0():
    """Index v5.0.2 replaced Terminal-Bench 4.0 with 4.1. A 4.0-only entry gets no score:
    the two versions differ by up to 2.5 points, so a mix of them is not comparable."""
    both = {"name": "A", "scores": {"terminalbench-4-0": 0.5, "terminalbench-4-1": 0.52}}
    only_new = {"name": "B", "scores": {"terminalbench-4-1": 0.4}}
    only_old = {"name": "C", "scores": {"terminalbench-4-0": 0.6}}
    assert artificialanalysis._measured(both)["terminal_bench"] == 52.0
    assert artificialanalysis._measured(only_new)["terminal_bench"] == 40.0
    assert artificialanalysis._measured(only_old)["terminal_bench"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("board_text", "page_version", "expected_version"),
    [
        ("Intelligence Index v4.1. Intelligence Index v5.0.2.", None, "5.0.2"),
        ("Intelligence Index v4.1. Intelligence Index v5.0.2.", "4.1", "5.0.2"),
        # The board's own version is authoritative: an off-board page never relabels it.
        ("Intelligence Index v4.1. Intelligence Index v5.0.2.", "5.0.10", "5.0.2"),
        # A board that names no version takes the pages' newest, then the archive's.
        ("", "5.0.10", "5.0.10"),
        ("", None, "4.3"),
    ],
)
async def test_artificialanalysis_fetch_reads_current_measurements_and_versions(
    monkeypatch, board_text, page_version, expected_version
):
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    archive = list(aa_known(board).values())
    entry = next(row for row in board if row["slug"] == "claude-haiku-5-5-low")
    entry["scores"] = {"frontiercode-2-0": 0.443797727, "terminalbench-4-1": 0.52}
    board_raw = board_text + _rsc_script(
        json.dumps({"initialModels": board}, separators=(",", ":"))
    )
    pages = {artificialanalysis.URL: board_raw}
    sold = []
    if page_version:
        # A sold model from the archive that is absent from the current leaderboard.
        slug = "separate-model"
        archive.append({"source_slug": slug, "model_key": slug})
        sold.append({"model_key": slug})
        record = artificialanalysis._records(artificialanalysis._payload(fixture(AA_VARIANT)))[
            entry["slug"]
        ]
        record.update(
            slug=slug,
            name="Separate Model",
            release={"name": "Separate Model"},
            headline={"outputSpeed": 116.8624, "timeToFirstAnswerToken": 334.6265},
            frontierCode=0.75,
            frontierCode20=0.0,
        )
        pages[f"{artificialanalysis.SITE_URL}/{slug}"] = (
            f"Intelligence Index v{page_version}" + _rsc_script(
                json.dumps(record, separators=(",", ":"))
            )
        )

    def latest(_path, source):
        if source == artificialanalysis.SOURCE:
            return archive, {"benchmark_version": "4.3"}
        return sold, {}

    monkeypatch.setattr("kvasir.db.latest", latest)
    monkeypatch.setattr(artificialanalysis, "PAGE_PAUSE_S", 0)
    requests = []

    def respond(request):
        url = str(request.url)
        requests.append(url)
        return httpx.Response(200, text=pages[url])

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        rows, meta = await artificialanalysis.fetch(client)
    assert requests == list(pages)
    assert meta["benchmark_version"] == expected_version
    assert meta["terminal_bench_label"] == "Terminal-Bench 4.1"
    assert meta["frontiercode_label"] == "FrontierCode-AA 2.0"
    by_slug = {row["source_slug"]: row for row in rows}
    assert by_slug[entry["slug"]]["frontiercode"] == 44.4
    assert by_slug["claude-haiku-5-5"]["frontiercode"] is None
    if page_version:
        row = by_slug[slug]
        assert row["effort"] == "low"
        assert row["frontiercode"] == 0.0
        assert (row["tokens_per_second"], row["first_answer_seconds"]) == (116.9, 334.6)


async def _fetch_with_off_board_page(monkeypatch, status: int, text: str):
    """A warm archive that knows every board variant, plus one sold model the board dropped."""
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    archive = list(aa_known(board).values())
    slug = "separate-model"
    archive.append({"source_slug": slug, "model_key": slug})
    pages = {
        artificialanalysis.URL: "Intelligence Index v5.0.2."
        + _rsc_script(json.dumps({"initialModels": board}, separators=(",", ":"))),
        f"{artificialanalysis.SITE_URL}/{slug}": (status, text),
    }

    def latest(_path, source):
        if source == artificialanalysis.SOURCE:
            return archive, {"benchmark_version": "5.0.2"}
        return [{"model_key": slug}], {}

    monkeypatch.setattr("kvasir.db.latest", latest)
    monkeypatch.setattr(artificialanalysis, "PAGE_PAUSE_S", 0)

    def respond(request):
        page = pages[str(request.url)]
        code, body = page if isinstance(page, tuple) else (200, page)
        return httpx.Response(code, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        return await artificialanalysis.fetch(client)


def _separate_model_page(name: str = "Separate Model") -> str:
    record = artificialanalysis._records(artificialanalysis._payload(fixture(AA_VARIANT)))[
        "claude-haiku-5-5-low"
    ]
    record.update(slug="separate-model", name=name, release={"name": name})
    return "Intelligence Index v4.1" + _rsc_script(json.dumps(record, separators=(",", ":")))


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", "<html><body>Moved</body></html>"])
async def test_an_off_board_page_that_answers_without_the_model_fails_the_run(monkeypatch, text):
    """HTTP 200 with no record of the model is a changed page, not a retirement."""
    with pytest.raises(ValueError, match="no record for separate-model"):
        await _fetch_with_off_board_page(monkeypatch, 200, text)


@pytest.mark.asyncio
async def test_an_off_board_page_for_a_different_release_fails_the_run(monkeypatch):
    with pytest.raises(ValueError, match="no record for separate-model"):
        await _fetch_with_off_board_page(monkeypatch, 200, _separate_model_page("Other Model"))


@pytest.mark.asyncio
async def test_an_off_board_page_that_still_lists_the_model_keeps_it(monkeypatch):
    rows, meta = await _fetch_with_off_board_page(monkeypatch, 200, _separate_model_page())
    assert meta["off_board"] == ["separate-model"]
    assert any(row["model_key"] == "separate-model" for row in rows)
    assert meta["benchmark_version"] == "5.0.2"  # the board's, not the page's older 4.1


@pytest.mark.asyncio
async def test_an_off_board_page_that_is_gone_retires_the_model(monkeypatch):
    rows, meta = await _fetch_with_off_board_page(monkeypatch, 404, "Not found")
    assert "off_board" not in meta
    assert not any(row["model_key"] == "separate-model" for row in rows)


@pytest.mark.asyncio
async def test_artificialanalysis_refuses_a_board_that_folds_below_the_minimum(monkeypatch):
    """parse_board counts entries; the fold can merge them, so the minimum holds after it too."""
    board = artificialanalysis.parse_board(fixture(AA_BOARD))
    known = aa_known(board)
    for row in known.values():
        row["model_key"] = "one-model"  # every variant folds into one (model, effort)
    pages = {
        artificialanalysis.URL: "Intelligence Index v5.0.2."
        + _rsc_script(json.dumps({"initialModels": board}, separators=(",", ":")))
    }
    monkeypatch.setattr(
        "kvasir.db.latest",
        lambda _p, source: (list(known.values()), {}) if source == artificialanalysis.SOURCE else ([], {}),
    )
    monkeypatch.setattr(artificialanalysis, "PAGE_PAUSE_S", 0)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=pages[str(request.url)]))
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(ValueError, match="after folding"):
            await artificialanalysis.fetch(client)


def test_artificialanalysis_treats_an_undefined_effort_as_absent():
    """Next.js writes an undefined value as "$undefined"; it is no effort, not a crash."""
    assert artificialanalysis._effort({"isReasoning": True, "effort": "$undefined"}) == "default"
    assert artificialanalysis._effort({"isReasoning": True, "effort": {"slug": "$undefined"}}) == "default"
    assert artificialanalysis._effort({"isReasoning": "$undefined", "effort": {"slug": "high"}}) == "default"
    assert artificialanalysis._effort({"isReasoning": True, "effort": {"slug": "high"}}) == "high"


# ---- Artificial Analysis Coding Agent Index ----

AA_AGENTS = "artificialanalysis-coding-agents.html"


def _agents_page(entries: list, version: str = "2.1", comparisons: list | None = None) -> str:
    """A page with the given table in its RSC stream, shaped as the real one is."""
    props = {"benchmarkRows": entries}
    refs = []
    if comparisons is not None:
        props["comparisons"] = []
        for comparison in comparisons:
            row, *rest = comparison["rows"]
            props["comparisons"].append({**comparison, "rows": [f"$69:{len(refs)}", *rest]})
            refs.append(row)
    chunk = "68:" + json.dumps(["$", "div", None, props], separators=(",", ":"))
    chunk += "\n69:" + json.dumps(refs, separators=(",", ":")) + "\n"
    version_text = f"Artificial Analysis Coding Agent Index v{version} · Higher is better" if version else ""
    return f"<html><body><div>{version_text}</div>{_rsc_script(chunk)}</body></html>"


def _agent_entries() -> list[dict]:
    stream = artificialanalysis._payload(fixture(AA_AGENTS))
    start = stream.find('"benchmarkRows":[') + len('"benchmarkRows":')
    table, _ = json.JSONDecoder().raw_decode(stream, start)
    return [aa_agents._resolve(stream, entry) for entry in table]


@pytest.fixture
def split_agent_entries():
    template = next(row for row in _agent_entries() if row["agentSlug"] == "codex")
    main = [
        {**template, "id": f"main-{i}", "model": template["model"] if i < 38 else None}
        for i in range(46)
    ]
    comparisons = []
    for group, model_slug in enumerate(("gpt-6-luna", "glm-5-3-flash")):
        rows = [
            {**main[group], "indexScore": 0.01, "agentSlug": "duplicate"},
            *[
                {
                    **template,
                    "id": f"{model_slug}-{i}",
                    "model": template["model"] if i < 12 else None,
                    "agentSlug": None if i % 2 == 0 else "",
                    "harnessSlug": ("devin-cli", "qwen-code", "pi", "mini-swe-agent")[i % 4],
                }
                for i in range(13)
            ],
        ]
        comparisons.append({"modelSlug": model_slug, "rows": rows})
    return main, comparisons


def test_aa_agents_combines_the_split_table(split_agent_entries):
    main, comparisons = split_agent_entries
    rows, meta = aa_agents.parse(_agents_page(main, comparisons=comparisons))
    assert meta["row_count"] == len(rows) == 72
    assert meta["named_count"] == 62
    expected = {entry["id"]: entry["harnessSlug"] for c in comparisons for entry in c["rows"][1:]}
    expected.update({entry["id"]: entry["agentSlug"] for entry in main})
    by_id = {row["source_id"]: row for row in rows}
    assert {row_id: row["harness"] for row_id, row in by_id.items()} == expected
    for entry in main[:2]:
        assert by_id[entry["id"]]["score"] == round(entry["indexScore"] * 100, 1)


def test_aa_agents_refuses_the_split_table_without_comparisons(split_agent_entries):
    main, _ = split_agent_entries
    with pytest.raises(ValueError, match="read 46 rows"):
        aa_agents.parse(_agents_page(main))


def test_aa_agents_refuses_comparison_rows_whose_components_differ(split_agent_entries):
    main, comparisons = split_agent_entries
    rows = comparisons[1]["rows"]
    rows[1] = {**rows[1], "evals": rows[1]["evals"][:2]}
    with pytest.raises(ValueError, match="components"):
        aa_agents.parse(_agents_page(main, comparisons=comparisons))


def test_aa_agents_reads_the_whole_table():
    rows, meta = aa_agents.parse(fixture(AA_AGENTS))
    assert meta["benchmark_version"] == "2.1"
    assert meta["row_count"] == len(rows) == 68  # eight of them by RSC reference to the cards
    assert sum(1 for r in rows if r["identified"]) == 62
    assert meta["named_count"] == 61  # named, priced and timed
    assert [c["key"] for c in meta["components"]] == ["frontiercode", "swe_atlas_qna", "terminal_bench"]
    assert meta["as_of"].startswith("2026-12-01")

    sol = next(r for r in rows if (r["model_key"], r["effort"], r["harness"]) == ("gpt-6.2-sol", "high", "codex"))
    assert (sol["score"], sol["cost_uusd"], sol["wall_seconds"], sol["steps"]) == (47.5, 763844, 635.4, 42)
    assert sol["components"] == {"frontiercode": 38.3, "swe_atlas_qna": 50.5, "terminal_bench": 53.5}
    assert isinstance(sol["cost_uusd"], int)  # money stays integer micro-dollars

    copilot_rows = {(r["model_key"], r["effort"]) for r in rows if r["copilot_harness"]}
    assert copilot_rows == {("gpt-6-luna", "max"), ("glm-5.3-flash", "max")}
    # One harness, two spellings on the site: one label.
    assert {r["harness_label"] for r in rows if r["harness"] == "copilot-cli"} == {"Copilot CLI"}
    assert {r["harness_label"] for r in rows if r["harness"] == "opencode"} == {"OpenCode"}

    opus = next(r for r in rows if r["model_key"] == "opus-5.5")
    assert (opus["effort"], opus["harness"], opus["score"]) == ("max", "claude-code", 58.2)
    assert 0.07 < opus["fallback_rate"] < 0.09  # Claude Code's default fallback, 77 of 966


def test_aa_agents_never_names_a_row_without_one_model_and_one_effort():
    rows, _ = aa_agents.parse(fixture(AA_AGENTS))
    unnamed = sorted(r["source_name"] for r in rows if not r["identified"])
    assert unnamed == [
        "Claude Code - Qwen3.8 Max",
        "Claude Code - Step 5 Preview",
        "Devin CLI - GLM-5.3-Flash",
        "Devin CLI - GPT-6 Luna (Max)",  # "Max" is only in its display name
        "Devin Fusion CLI - Claude Opus 5.5 Max + GPT-6 Luna High",  # a router: two models
        "Mirror - Beam 1.0",
    ]
    for row in rows:
        if not row["identified"]:
            assert row["effort"] == "default" and row["model_key"] == ""


def test_aa_agents_refuses_a_half_read_page():
    entries = _agent_entries()
    with pytest.raises(ValueError, match="rows"):
        aa_agents.parse(_agents_page(entries[: aa_agents.MIN_ROWS - 1]))
    # Enough rows, but too few that name a model at an effort with a cost and a time.
    blanked = [{**e, "model": None} for e in entries[:30]] + entries[30:]
    with pytest.raises(ValueError, match="named rows"):
        aa_agents.parse(_agents_page(blanked))
    assert aa_agents.parse(_agents_page(entries))[1]["row_count"] == 68


def test_aa_agents_refuses_an_unresolved_comparison_row(split_agent_entries):
    main, comparisons = split_agent_entries
    comparisons[0]["rows"][1] = "$69:999"
    with pytest.raises(ValueError, match="row"):
        aa_agents.parse(_agents_page(main, comparisons=comparisons))


def test_aa_agents_refuses_a_row_without_an_id():
    entries = _agent_entries()
    entries[0].pop("id")
    with pytest.raises(ValueError, match="row"):
        aa_agents.parse(_agents_page(entries))


def test_aa_agents_refuses_an_identified_run_without_a_harness():
    entries = _agent_entries()
    entry = next(e for e in entries if e["agentSlug"] == "codex")
    entry["agentSlug"] = entry["harnessSlug"] = ""
    with pytest.raises(ValueError, match="harness"):
        aa_agents.parse(_agents_page(entries))


def test_aa_agents_requires_scores_for_the_named_minimum():
    entries = _agent_entries()
    for entry in entries:
        entry.pop("indexScore", None)
    with pytest.raises(ValueError, match="named rows"):
        aa_agents.parse(_agents_page(entries))


def test_aa_agents_refuses_mixed_versions_of_one_component():
    entries = _agent_entries()
    component = next(e for e in entries[1]["evals"] if e["datasetIndexName"] == "frontiercode-v2.0")
    component["datasetIndexName"] = "frontiercode-v3.0"
    with pytest.raises(ValueError, match="components"):
        aa_agents.parse(_agents_page(entries))


def test_aa_agents_archives_a_row_with_an_undefined_effort_unnamed():
    """Live on 2026-12-13: three reasoning rows carried `"effort": "$undefined"`. Each is
    archived without an identity, never shown with numbers, and the page still parses."""
    entries = _agent_entries()
    targets = [e for e in entries if isinstance(e.get("model"), dict)][:3]
    for entry in targets:
        entry["model"] = {**entry["model"], "effort": "$undefined"}
    targets[0]["agentCreator"] = "$undefined"
    targets[0]["mean"] = {**targets[0]["mean"], "costUsd": "$undefined"}
    rows, meta = aa_agents.parse(_agents_page(entries))
    by_id = {row["source_id"]: row for row in rows}
    for entry in targets:
        row = by_id[entry["id"]]
        assert (row["identified"], row["model_key"], row["effort"]) == (False, "", "default")
    assert by_id[targets[0]["id"]]["cost_uusd"] is None
    assert meta["row_count"] == 68


def test_aa_agents_refuses_a_page_without_its_index_version():
    with pytest.raises(ValueError, match="version"):
        aa_agents.parse(_agents_page(_agent_entries(), version=""))


def test_aa_agents_refuses_rows_whose_components_differ():
    entries = _agent_entries()
    entries[5] = {**entries[5], "evals": entries[5]["evals"][:2]}
    with pytest.raises(ValueError, match="components"):
        aa_agents.parse(_agents_page(entries))


# ---- LiveNerf ----


def test_livenerf_reads_its_results_table():
    rows, meta = livenerf.parse(fixture("livenerf-readme.md"))
    assert meta["model"] == "Claude Opus 5.5" and meta["license"] == "MIT"
    assert [r["window"] for r in rows] == [0, 1, 2, 3, 4, 5]
    assert rows[0]["baseline"] and rows[0]["delta"] is None
    latest = rows[-1]
    assert (latest["delta"], latest["delta_se"], latest["decision"]) == (0.031, 0.024, "no change")
    assert (latest["days"], latest["starts"], latest["ends"]) == ([51, 60], "2026-11-13", "2026-11-22")
    assert rows[2]["delta"] == -0.015
    assert all(r["model_key"] == "opus-5.5" for r in rows)


def test_livenerf_refuses_a_table_without_a_decision_or_with_one_row():
    readme = fixture("livenerf-readme.md")
    with pytest.raises(ValueError, match="decision"):
        livenerf.parse(readme.replace("| decision |", "| verdict |"))
    lines = readme.splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("| 0 |"))
    with pytest.raises(ValueError, match="windows"):
        livenerf.parse("\n".join(lines[: at + 1]))
