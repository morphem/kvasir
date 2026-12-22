"""The Personal lens: three plan readers, the 48-hour evidence grace, Option C and its API.

Everything here is offline: the plan documents are saved public fixtures, and the AA board is the
live board of 2026-12-14 as Kvasir v2.24 served it (`personal-aa-board.json`). The expected picks
are the strict-policy table of the v2.25 evidence gate.
"""

import asyncio
import json
import re
import tempfile
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from conftest import fixture, plan_readings, september_board
from fastapi.testclient import TestClient

from kvasir import api, cadence, db, personal
from kvasir.collectors import (
    aa_agents,
    artificialanalysis,
    copilot,
    personal_chatgpt,
    personal_claude,
    personal_google,
    plans,
)
from kvasir.config import Settings
from kvasir.failures import classify

NOW = datetime(2026, 12, 14, 13, 0, tzinfo=timezone.utc)


def board() -> list[dict]:
    return json.loads(fixture("personal-aa-board.json"))["rows"]


def states(hours_ago: float = 1, failing: bool = False, skip: str | None = None) -> list[dict]:
    readings = {}
    for module, rows, meta in plan_readings():
        if module.SOURCE == skip:
            continue
        success = (NOW - timedelta(hours=hours_ago)).isoformat(timespec="seconds")
        readings[module.SOURCE] = (rows, meta, {"last_success": success, "failing": failing})
    return personal.plan_states(readings, NOW)


def label(slot: dict) -> str | None:
    return slot["pick"]["label"] if slot.get("pick") else None


def roles(view: dict, patience: str) -> tuple:
    r = view["plans_by_patience"][patience]["roles"]
    return label(r["architect"]), label(r["worker"]), label(r["subagent"])


# ---------- ChatGPT Plus · Codex CLI ----------


def chatgpt(pricing=None, models=None, selection=None):
    return personal_chatgpt.parse(
        pricing if pricing is not None else fixture("plan-codex-pricing.md"),
        models if models is not None else fixture("plan-codex-models.md"),
        selection if selection is not None else fixture("plan-codex-model-selection.md"),
    )


FULL = ["low", "medium", "high", "xhigh", "max"]


def test_chatgpt_plus_reads_eight_models_from_the_matrix_and_the_plus_column():
    rows, meta = chatgpt()
    by_key = {row["model_key"]: row for row in rows}
    assert set(by_key) == {
        "gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-sol", "gpt-6-luna",
        "gpt-6.2-astra", "gpt-6-astra", "gpt-6.1-sol",
    }
    assert all(row["status"] == "included" and row["effort"] == "default" for row in rows)
    assert meta["effort_extract"]["reviewed"] is True
    assert meta["documents"][-1] == "https://learn.chatgpt.com/docs/model-selection"


def test_codex_effort_joins_the_selection_guide_and_the_reviewed_extract():
    by_key = {row["model_key"]: row for row in chatgpt()[0]}
    # Model selection guide: every "GPT-<version> <Name> · <Effort>" mention.
    assert by_key["gpt-6.3-astra"]["efforts"] == FULL
    assert by_key["gpt-6.2-sol"]["efforts"] == ["low", "medium", "high", "xhigh"]
    assert by_key["gpt-6.1-terra"]["efforts"] == ["low", "medium", "high"]
    # Models page: Luna "up to Max" adds Max to the guide's Low to Extra High.
    assert by_key["gpt-6-luna"]["efforts"] == FULL
    assert by_key["gpt-6-astra"]["efforts"] == ["low"]
    # Not named at any effort in either document: nothing is granted.
    for key in ("gpt-6-sol", "gpt-6.2-astra", "gpt-6.1-sol"):
        assert by_key[key]["efforts"] == [] and by_key[key]["efforts_basis"] == "", key
    assert "Model selection guide" in by_key["gpt-6.2-sol"]["efforts_basis"]


def test_the_selection_guide_reads_only_known_effort_words():
    rows, meta = chatgpt(selection=fixture("plan-codex-model-selection.md") + "\n**GPT-6.1 Terra · Pro**\n")
    assert {row["model_key"]: row for row in rows}["gpt-6.1-terra"]["efforts"] == ["low", "medium", "high"]
    assert meta["effort_extract"]["model_selection"]["unread_words"] == ["Pro"]


def test_a_half_read_selection_guide_is_refused():
    raw = fixture("plan-codex-model-selection.md")
    # The numbered list alone: 8 pairs over 4 models, under MIN_SELECTION_PAIRS.
    with pytest.raises(ValueError, match="8 model-effort pairs .* model-selection"):
        chatgpt(selection=raw.split("**Model strengths**")[0])
    with pytest.raises(ValueError, match="model-selection"):
        chatgpt(selection="# Model selection\n\nNothing here.")


def test_selection_text_outside_the_cli_is_not_read():
    raw = fixture("plan-codex-model-selection.md")
    at = raw.index("## Find the right model")
    scoped = raw[:at] + '<ContentModeSwitch group="codex-surface" ids="app,web">\n' + raw[at:] + "\n</ContentModeSwitch>\n"
    # Only the numbered list still reaches the CLI, and that is a half read.
    with pytest.raises(ValueError, match="8 model-effort pairs"):
        chatgpt(selection=scoped)
    cli = scoped.replace('ids="app,web">', 'ids="app,web,cli">')
    assert {row["model_key"]: row for row in chatgpt(selection=cli)[0]}["gpt-6.1-terra"]["efforts"] == ["low", "medium", "high"]


def test_a_changed_effort_section_withdraws_only_the_models_page_statements():
    models = fixture("plan-codex-models.md").replace(
        "For Luna, start with **High**.", "For Luna, start with **Medium**."
    )
    rows, meta = chatgpt(models=models)
    assert meta["effort_extract"]["reviewed"] is False
    by_key = {row["model_key"]: row for row in rows}
    assert by_key["gpt-6-luna"]["efforts"] == ["low", "medium", "high", "xhigh"]  # no "up to Max"
    assert by_key["gpt-6-astra"]["efforts"] == []
    assert by_key["gpt-6.3-astra"]["efforts"] == FULL


def test_the_plus_astra_note_is_reviewed_and_scoped_to_app_and_web():
    rows, meta = chatgpt()
    extract = meta["effort_extract"]
    assert extract["sections_in_cli"] is True and extract["plus_notes_reviewed"] is True
    limit = extract["plus_limits"]["gpt-6.3-astra"]
    assert limit["efforts"] == ["low", "medium"] and limit["surfaces"] == ["app", "web"]
    assert limit["quote"] in fixture("plan-codex-models.md")
    # The note does not reach the CLI, so it does not clamp the Codex CLI grant.
    assert {row["model_key"]: row for row in rows}["gpt-6.3-astra"]["efforts"] == FULL


def test_a_new_plus_effort_note_withdraws_every_effort():
    models = fixture("plan-codex-models.md").replace(
        "Luna suits focused, repeatable tasks.",
        "Luna suits focused, repeatable tasks.\n\nOn Plus, Luna offers **Low** only.",
    )
    rows, meta = chatgpt(models=models)
    assert meta["effort_extract"]["plus_notes_reviewed"] is False
    assert meta["effort_extract"]["reviewed"] is False
    assert all(row["efforts"] == [] for row in rows)


def test_the_plus_note_moved_into_the_cli_withdraws_every_effort():
    models = fixture("plan-codex-models.md").replace(
        '<ContentModeSwitch group="codex-surface" ids="app,web">',
        '<ContentModeSwitch group="codex-surface" ids="app,web,cli">',
    )
    rows, meta = chatgpt(models=models)
    assert meta["effort_extract"]["reviewed"] is False
    assert all(row["efforts"] == [] for row in rows)


def test_effort_sections_outside_the_cli_withdraw_the_models_page_statements():
    raw = fixture("plan-codex-models.md")
    at = raw.index("### Pick a reasoning effort")
    start = raw.rfind('ids="app,web,cli,ide"', 0, at)
    models = raw[:start] + 'ids="app,web,ide"' + raw[start + len('ids="app,web,cli,ide"') :]
    rows, meta = chatgpt(models=models)
    assert meta["effort_extract"]["sections_in_cli"] is False
    assert meta["effort_extract"]["reviewed"] is False
    by_key = {row["model_key"]: row for row in rows}
    assert by_key["gpt-6-astra"]["efforts"] == [] and by_key["gpt-6-luna"]["efforts"] == FULL[:4]


def test_a_plus_limit_clamps_the_cli_only_when_it_reaches_the_cli(monkeypatch):
    limits = {"gpt-6-luna": {"efforts": ["low", "medium"], "surfaces": ["app"], "quote": "test"}}
    monkeypatch.setitem(personal_chatgpt.EFFORT_EXTRACT["plus_notes"], "limits", limits)
    assert {row["model_key"]: row for row in chatgpt()[0]}["gpt-6-luna"]["efforts"] == FULL
    limits["gpt-6-luna"]["surfaces"] = ["app", "cli"]
    assert {row["model_key"]: row for row in chatgpt()[0]}["gpt-6-luna"]["efforts"] == ["low", "medium"]


def test_the_selection_guide_redirected_to_another_host_is_refused():
    def handler(request):
        if request.url.host == "learn.chatgpt.com" and request.url.path == "/docs/model-selection.md":
            return httpx.Response(301, headers={"location": "https://elsewhere.example/docs/model-selection.md"})
        if request.url.path == "/docs/models.md":
            return httpx.Response(200, text=fixture("plan-codex-models.md"))
        return httpx.Response(200, text=fixture("plan-codex-pricing.md"))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await personal_chatgpt.fetch(client)

    with pytest.raises(ValueError, match="redirected"):
        asyncio.run(go())


def test_the_models_page_redirected_to_another_host_is_refused():
    def handler(request):
        if request.url.host == "learn.chatgpt.com" and request.url.path == "/docs/models.md":
            return httpx.Response(301, headers={"location": "https://elsewhere.example/docs/models.md"})
        return httpx.Response(200, text=fixture("plan-codex-pricing.md"))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await personal_chatgpt.fetch(client)

    with pytest.raises(ValueError, match="redirected"):
        asyncio.run(go())


def test_chatgpt_plus_refuses_a_page_without_the_plus_column():
    with pytest.raises(ValueError, match="Plus column"):
        chatgpt(pricing=fixture("plan-codex-pricing.md").replace('id: "plus"', 'id: "plus-old"'))


def test_chatgpt_plus_refuses_when_the_cli_is_not_on_plus():
    raw = fixture("plan-codex-pricing.md")
    at = raw.index('name: "Codex CLI"')
    raw = raw[:at] + raw[at:].replace('plus: "available"', 'plus: "unavailable"', 1)
    with pytest.raises(ValueError, match="Codex CLI"):
        chatgpt(pricing=raw)


def test_chatgpt_plus_refuses_a_half_read_page():
    raw = fixture("plan-codex-pricing.md")
    raw = re.sub(r"<TableWrapper.*?</TableWrapper>", "", raw, flags=re.S)
    with pytest.raises(ValueError, match="local-messages"):
        chatgpt(pricing=raw)
    matrix_only = raw.replace('name: "GPT-6.1 Terra"', 'name: "Terra"').replace(
        'name: "GPT-6 Sol and Luna"', 'name: "Sol and Luna"'
    )
    with pytest.raises(ValueError):
        chatgpt(pricing=matrix_only)


def test_chatgpt_plus_refuses_tables_that_disagree():
    raw = fixture("plan-codex-pricing.md").replace(
        '<td>GPT-6.2 Sol</td>\n      <td style="text-align:center">17-180</td>',
        '<td>GPT-6.2 Sol</td>\n      <td style="text-align:center">—</td>',
    )
    with pytest.raises(ValueError, match="disagree"):
        chatgpt(pricing=raw)


# ---------- Claude Pro · Claude Code ----------


def claude(config=None, pro=None, fable=None):
    return personal_claude.parse(
        config if config is not None else fixture("plan-claude-model-config.md"),
        pro if pro is not None else fixture("plan-claude-pro.html"),
        fable if fable is not None else fixture("plan-claude-fable.html"),
    )


def test_claude_pro_includes_the_alias_models_and_bills_fable_extra():
    rows, meta = claude()
    by_key = {row["model_key"]: row for row in rows}
    ladder = ["low", "medium", "high", "xhigh", "max"]
    for key in ("opus-5.5", "sonnet-5.5", "haiku-5.5"):
        assert by_key[key]["status"] == "included" and by_key[key]["efforts"] == ladder
    assert meta["default_model"] == "opus-5.5"
    fable = by_key["fable"]
    assert fable["family"] is True and fable["status"] == "extra_charge"
    # Selectable by model ID, with no statement about Pro: unknown, never included.
    assert by_key["opus-5"]["status"] == by_key["sonnet-5"]["status"] == "unknown"


def test_claude_pro_reads_account_type_table_and_later_effort_ranges():
    config = """
### `default` model setting

| Account type | Default model |
| :- | :- |
| Pro, Max, Ultra, Team, and Anthropic API | Opus 5.6 |
| Enterprise | Opus 5.5 |

### Model aliases

| Provider | `opus` | `sonnet` | `haiku` |
| :- | :- | :- | :- |
| Anthropic API | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 |

### Adjust effort level

| Model | Levels |
| :- | :- |
| Fable models | `low`, `medium`, `high`, `xhigh`, `max` |
| Opus 4.7 and later, Sonnet 5 and later, and Haiku 5.5 | `low`, `medium`, `high`, `xhigh`, `max` |
| Opus 4.6 and Sonnet 4.6 | `low`, `medium`, `high`, `max` |

## Version history

| Version | Change |
| :- | :- |
| v2.1.354 | `opus` resolves to Opus 5.6 and `sonnet` to Sonnet 5.6. |
| v2.1.284 | `sonnet` resolves to Sonnet 5.5 on the Anthropic API |
| v2.1.280 | `opus` resolves to Opus 5.5 on the Anthropic API, Claude Platform on AWS |
"""
    rows, meta = claude(config=config)
    by_key = {row["model_key"]: row for row in rows}
    ladder = ["low", "medium", "high", "xhigh", "max"]
    assert meta["default_model"] == "opus-5.6"
    for key in ("opus-5.6", "sonnet-5.6", "opus-5.5", "sonnet-5.5", "haiku-5.5"):
        assert by_key[key]["status"] == "included"
        assert by_key[key]["efforts"] == ladder
    assert by_key["opus-5.6"]["conditions"] == "the Pro default"
    assert "previous alias" in by_key["opus-5.5"]["conditions"]
    assert "previous alias" in by_key["sonnet-5.5"]["conditions"]
    assert by_key["opus-4.6"]["status"] == "unknown"
    assert by_key["opus-4.6"]["efforts"] == ["low", "medium", "high", "max"]
    assert "later" not in by_key


def test_claude_pro_refuses_articles_that_lost_their_statements():
    with pytest.raises(ValueError, match="Claude Code access"):
        claude(pro=fixture("plan-claude-pro.html").replace("Claude Code access", "Claude access"))
    with pytest.raises(ValueError, match="Fable article"):
        claude(fable=fixture("plan-claude-fable.html").replace("pay-as-you-go usage credits", "credits"))
    with pytest.raises(ValueError, match="alias table"):
        claude(config=fixture("plan-claude-model-config.md").replace("| `haiku` |", "| `small` |"))


class _Response:
    def __init__(self, text, headers=None, status=200):
        self.text, self.headers, self.status_code = text, headers or {}, status


def test_a_challenge_page_is_refused_and_never_retried():
    for response in (
        _Response("<html><title>Just a moment...</title>", status=503),
        _Response("ok", headers={"cf-mitigated": "challenge"}, status=403),
        _Response('<script src="/cdn-cgi/challenge-platform/h/b/orchestrate"></script>'),
    ):
        with pytest.raises(ValueError, match="challenge") as caught:
            plans.refuse_challenge(response)
        failure = classify(caught.value, now=NOW)
        assert failure["category"] == "invalid_data" and failure["transient"] is False
        assert cadence.retry_deadline(
            personal_claude.SOURCE, cadence.iso(NOW), NOW, failure, False
        ) is None
    plans.refuse_challenge(_Response(fixture("plan-claude-pro.html")))  # the real article passes


def test_the_claude_fetch_stops_at_a_challenge_before_the_status_check():
    def handler(request):
        if request.url.host == "support.claude.com":
            return httpx.Response(503, text="<title>Just a moment...</title>")
        return httpx.Response(200, text=fixture("plan-claude-model-config.md"))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await personal_claude.fetch(client)

    with pytest.raises(ValueError, match="challenge"):
        asyncio.run(go())


def test_a_redirect_to_another_host_is_refused():
    def handler(request):
        if request.url.host == "learn.chatgpt.com":
            return httpx.Response(301, headers={"location": "https://elsewhere.example/docs/pricing.md"})
        return httpx.Response(200, text=fixture("plan-codex-pricing.md"))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await personal_chatgpt.fetch(client)

    with pytest.raises(ValueError, match="redirected"):
        asyncio.run(go())


# ---------- Paid Google AI Pro · Antigravity CLI ----------


def test_google_ai_pro_reads_the_plan_matrix_and_the_cli_efforts():
    rows, _ = personal_google.parse(fixture("plan-antigravity-models.md"))
    by_key = {row["model_key"]: row for row in rows}
    assert by_key["gemini-4-neon"]["efforts"] == ["low", "medium", "high", "xhigh"]
    assert by_key["gemini-4-hydrogen"]["efforts"] == ["low", "medium", "high", "xhigh"]
    assert by_key["gemini-4-carbon"]["efforts"] == ["low", "medium", "high"]
    for key in ("gemini-4-argon", "gemini-3.8-flash", "gemini-3.1-pro"):
        assert by_key[key]["status"] == "unavailable"
    # Claude inside Antigravity is a cross-vendor route: context, never a Personal pick.
    assert by_key["opus-5.5"]["status"] == by_key["sonnet-5.5"]["status"] == "context"
    assert by_key["orchestrator"]["status"] == "context"


def test_google_ai_pro_handles_gemini_helium_parenthetical_and_short_names():
    raw = (
        fixture("plan-antigravity-models.md")
        .replace(
            "**Gemini 4 Neon** and **Gemini 4 Hydrogen** add a fourth level",
            "**Gemini Neon**, **Gemini Helium** (which defaults to `High`), and **Gemini Hydrogen** add a fourth level",
        )
        .replace("[Gemini 4 Neon]", "[Gemini Neon]")
        .replace("[Gemini 4 Carbon]", "[Gemini Carbon]")
        .replace("[Gemini 4 Hydrogen]", "[Gemini Hydrogen]")
        .replace("[Gemini 4 Argon]", "[Gemini Argon]")
        .replace(
            "| ![](/assets/image/icons/models/gemini.png)[Gemini Hydrogen](/blog/gemini-4-hydrogen-in-google-antigravity) | ✅ | ✅ | ✅ | ✅ |",
            "| ![](/assets/image/icons/models/gemini.png)[Gemini Helium](/blog/gemini-helium-in-google-antigravity) | ✅ | ✅ | ✅ | ✅ |\n"
            "| ![](/assets/image/icons/models/gemini.png)[Gemini Hydrogen](/blog/gemini-4-hydrogen-in-google-antigravity) | ✅ | ✅ | ✅ | ✅ |",
        )
    )
    rows, _ = personal_google.parse(raw)
    by_key = {row["model_key"]: row for row in rows}
    assert by_key["gemini-helium"]["status"] == "included"
    assert by_key["gemini-helium"]["efforts"] == ["low", "medium", "high", "xhigh"]
    assert by_key["gemini-4-neon"]["efforts"] == ["low", "medium", "high", "xhigh"]
    assert by_key["gemini-4-hydrogen"]["efforts"] == ["low", "medium", "high", "xhigh"]
    assert by_key["gemini-4-carbon"]["efforts"] == ["low", "medium", "high"]
    assert by_key["gemini-4-argon"]["status"] == "unavailable"


def test_google_ai_pro_refuses_a_page_without_its_column_or_mapping():
    raw = fixture("plan-antigravity-models.md")
    with pytest.raises(ValueError, match="Google AI Pro column"):
        personal_google.parse(raw.replace("| Google AI Pro |", "| Google AI Pro (paid) |"))
    with pytest.raises(ValueError, match="fourth level"):
        personal_google.parse(raw.replace("add a fourth level", "add another level"))


def test_plan_sources_are_daily_and_retried_once():
    for module in (personal_chatgpt, personal_claude, personal_google):
        assert cadence.interval_minutes(module.SOURCE) == 1440
        assert module.SOURCE in cadence.RETRY_SOURCES


# ---------- the 48-hour grace ----------


def test_evidence_holds_for_48_hours_after_the_last_successful_check():
    fresh = {s["id"]: s["state"] for s in states(hours_ago=47)}
    assert set(fresh.values()) == {"verified"}
    failing = {s["id"]: s["state"] for s in states(hours_ago=47, failing=True)}
    assert set(failing.values()) == {"grace"}  # amber, still used
    expired = states(hours_ago=49, failing=True)
    assert {s["state"] for s in expired} == {"unknown"} and all(not s["rows"] for s in expired)
    never = {s["id"]: s["state"] for s in states(skip=personal_claude.SOURCE)}
    assert never["claude-pro"] == "unknown"


def test_an_expired_plan_is_unknown_and_leaves_the_picks():
    readings = {}
    for module, rows, meta in plan_readings():
        hours = 49 if module.SOURCE == personal_google.SOURCE else 1
        readings[module.SOURCE] = (rows, meta, {"last_success": (NOW - timedelta(hours=hours)).isoformat()})
    view = personal.build(board(), personal.plan_states(readings, NOW))
    neon = [c for c in view["excluded"] if c["key"] == "gemini-4-neon"]
    assert neon and all(c["personal"]["status"] == "unknown" for c in neon)
    assert roles(view, "fast")[0] == "GPT-6.3 Astra · Max"  # as if Google were paused


# ---------- classification ----------


def find(view, key, effort, where=("candidates", "excluded")):
    for part in where:
        for c in view[part]:
            if c["key"] == key and c["effort"] == effort:
                return c
    raise AssertionError((key, effort))


def test_codex_efforts_follow_the_documents_and_check_effort_the_rest():
    view = personal.build(board(), states())
    documented = {
        "gpt-6.3-astra": ("low", "medium", "high", "xhigh", "max"),
        "gpt-6.2-sol": ("low", "medium", "high", "xhigh"),
        "gpt-6.1-terra": ("low", "medium", "high"),
        "gpt-6-luna": ("low", "medium", "high", "xhigh", "max"),
    }
    for key, efforts in documented.items():
        for effort in ("low", "medium", "high", "xhigh", "max"):
            c = find(view, key, effort)
            if effort in efforts:
                assert c["personal"]["status"] == "included" and c["available"], (key, effort)
            else:
                assert c["personal"]["status"] == "check_effort" and not c["available"], (key, effort)


def test_fable_is_extra_charge_and_deprecated_models_say_so():
    view = personal.build(board(), states())
    fable = find(view, "fable-5.2", "max")
    assert fable["personal"]["status"] == "extra_charge" and not fable["available"]
    for key in ("gpt-6.2-astra", "gpt-6-astra", "gpt-6.1-sol"):
        variants = [c for c in view["excluded"] if c["key"] == key]
        assert variants and all("deprecated on AA" in c["unavailable_reason"] for c in variants), key
    argon = find(view, "gemini-4-argon", "high", where=("excluded",))
    assert argon["personal"]["status"] == "unavailable"


def test_no_role_ever_holds_a_variant_that_is_not_included():
    for paused in (frozenset(), frozenset({"google-ai-pro"}), frozenset({"chatgpt-plus", "claude-pro"})):
        view = personal.build(board(), states(), paused)
        for plan in view["plans_by_patience"].values():
            for slot in plan["roles"].values():
                pick = slot.get("pick")
                if pick:
                    assert pick["personal"]["status"] == "included" and pick["personal"]["eligible"]
                    assert pick["personal"]["plan"] not in paused and pick["priced"]


# ---------- Option C ----------


ASTRA_FAST = ("GPT-6.3 Astra · Max", "GPT-6.3 Astra · Medium", "GPT-6.3 Astra · Medium")
ASTRA_SLOW = ("GPT-6.3 Astra · Max", "GPT-6.3 Astra · Extra High", "GPT-6.3 Astra · Extra High")


def test_option_c_matches_the_strict_evidence_gate():
    view = personal.build(board(), states())
    assert view["eligible_count"] == 44  # includes AA-deprecated models when a plan still offers them
    assert roles(view, "fast") == ASTRA_FAST
    assert roles(view, "balanced") == ASTRA_SLOW and roles(view, "any") == ASTRA_SLOW
    assert view["plans_by_patience"]["fast"]["roles"]["worker"]["quick"]["label"] == "GPT-6.3 Astra · Low"
    any_worker = view["plans_by_patience"]["any"]["roles"]["worker"]
    assert any_worker["quick"]["label"] == "GPT-6.3 Astra · Medium"
    sub = view["plans_by_patience"]["fast"]["roles"]["subagent"]
    assert sub["bar"]["score"] == 54.2 and sub["under_bar"] is False


@pytest.mark.parametrize(
    "paused, fast, balanced, any_",
    [
        (
            {"chatgpt-plus"},
            ("Gemini 4 Neon · Extra High", "Gemini 4 Neon · Low", "Gemini 4 Neon · Low"),
            ("Gemini 4 Neon · Extra High", "Gemini 4 Neon · Low", "Gemini 4 Neon · Low"),
            ("Gemini 4 Neon · Extra High", "Gemini 4 Neon · High", "Gemini 4 Neon · High"),
        ),
        ({"claude-pro"}, ASTRA_FAST, ASTRA_SLOW, ASTRA_SLOW),
        ({"google-ai-pro"}, ASTRA_FAST, ASTRA_SLOW, ASTRA_SLOW),
    ],
)
def test_pausing_a_plan_recomputes_every_role(paused, fast, balanced, any_):
    view = personal.build(board(), states(), frozenset(paused))
    assert roles(view, "fast") == fast and roles(view, "balanced") == balanced
    assert roles(view, "any") == any_
    assert view["paused"] == sorted(paused)


def test_every_plan_paused_leaves_empty_roles_with_a_reason():
    view = personal.build(board(), states(), frozenset(personal.PLAN_IDS))
    for plan in view["plans_by_patience"].values():
        for slot in plan["roles"].values():
            assert slot["pick"] is None and "No included" in slot["why"]


def _keys(value, found=None):
    found = set() if found is None else found
    if isinstance(value, dict):
        for key, inner in value.items():
            found.add(key)
            _keys(inner, found)
    elif isinstance(value, list):
        for inner in value:
            _keys(inner, found)
    return found


CREDIT_FIELDS = {
    "per_task_credits", "per_run_credits", "credit_usd", "credit_usd_verified", "credit_usd_quote",
    "base_day_credits", "extra_per_day", "month_credits", "day_credits", "spare_day_credits",
    "budget_tiers", "plans", "share_credits", "reference_credits",
}


def test_the_personal_plan_carries_no_credit_field():
    view = personal.build(board(), states())
    assert not (_keys(view) & CREDIT_FIELDS)
    assert not any("credit" in key for key in _keys(view))


def test_confirmed_keys_feed_the_off_board_recovery():
    confirmed = personal.confirmed_keys({m.SOURCE: rows for m, rows, _ in plan_readings()})
    assert {"gpt-6.3-astra", "opus-5.5", "gemini-4-neon"} <= confirmed
    assert "fable" not in confirmed and "gemini-4-argon" not in confirmed
    archived = [{"model_key": "gpt-6.3-astra", "source_slug": "gpt-6-3-astra"}]
    assert artificialanalysis.off_board([], confirmed, archived) == {"gpt-6.3-astra": "gpt-6-3-astra"}
    assert artificialanalysis.off_board([], set(), archived) == {}


# ---------- the API ----------


@pytest.fixture()
def local(monkeypatch):
    settings = Settings(data_dir=tempfile.mkdtemp(prefix="kvasir-personal-"))
    db.init(settings.db_path)
    monkeypatch.setattr(api, "settings", settings)
    return settings


def archive(settings, source, rows, meta):
    started = db.now_iso()
    snapshot_id, changed = db.archive(settings.db_path, source, rows, meta)
    db.log_run(settings.db_path, source, started, True, changed, len(rows), None, snapshot_id)


def seed_board(settings, with_plans=True):
    archive(settings, artificialanalysis.SOURCE, board(), {"benchmark_version": "5.0.2"})
    archive(settings, copilot.SOURCE, *copilot.parse(fixture("copilot-models-and-pricing.html")))
    archive(settings, aa_agents.SOURCE, *aa_agents.parse(fixture("artificialanalysis-coding-agents.html")))
    if with_plans:
        for module, rows, meta in plan_readings():
            archive(settings, module.SOURCE, rows, meta)


def test_the_api_serves_the_personal_lens(local):
    seed_board(local)
    client = TestClient(api.app)
    body = client.get("/api/view?lens=personal").json()
    assert body["lens"] == "personal" and body["ready"] is True
    assert set(body["plans_by_patience"]) == {"fast", "balanced", "any"}
    assert "plans" not in body and "budget_tiers" not in body
    assert not (_keys(body) & CREDIT_FIELDS)
    assert [s["id"] for s in body["subscriptions"]] == ["chatgpt-plus", "claude-pro", "google-ai-pro"]
    assert all(s["state"] == "verified" for s in body["subscriptions"])
    assert body["bifrost_url"].startswith("https://bifrost.blinkneuron.eu/harnesses/#mode=ind&")
    fast = body["plans_by_patience"]["fast"]["roles"]
    assert fast["architect"]["pick"]["label"] == "GPT-6.3 Astra · Max"
    assert all("agent_run" in slot for slot in fast.values() if slot.get("pick"))

    paused = client.get("/api/view?lens=personal&pause=chatgpt-plus").json()
    assert paused["paused"] == ["chatgpt-plus"]
    assert paused["plans_by_patience"]["fast"]["roles"]["architect"]["pick"]["label"] == "Gemini 4 Neon · Extra High"
    assert next(s for s in paused["subscriptions"] if s["id"] == "chatgpt-plus")["paused"] is True


@pytest.mark.parametrize(
    "query",
    ["lens=team", "lens=personal&pause=chatgpt-pro", "pause=claude-pro", "lens=organisation&pause=claude-pro"],
)
def test_the_api_rejects_unknown_lenses_and_plans(local, query):
    seed_board(local)
    assert TestClient(api.app).get(f"/api/view?{query}").status_code == 400


def test_the_organisation_view_is_unchanged_by_the_personal_lens(local):
    seed_board(local, with_plans=False)
    client = TestClient(api.app)
    before = client.get("/api/view").json()
    for module, rows, meta in plan_readings():
        archive(local, module.SOURCE, rows, meta)
    client.get("/api/view?lens=personal&pause=claude-pro")
    after = client.get("/api/view").json()
    assert before["plans"] == after["plans"]
    assert len(after["plans"]) * len(after["plans"]["heavy"]) == 9
    assert before["candidates"] == after["candidates"] and before["ladder"] == after["ladder"]
    assert after["lens"] == "organisation"
    assert "gpt-6.3-astra" in after["personal_keys"]
    # The Copilot-disabled Astra stays off the organisation board.
    assert not any(c["key"] == "gpt-6.3-astra" for c in after["candidates"])


def test_a_personal_view_never_reaches_the_verdict_log(local, monkeypatch):
    seed_board(local)
    client = TestClient(api.app)
    with db.connect(local.db_path) as conn:
        before = conn.execute("SELECT COUNT(*) AS n FROM recommendation").fetchone()["n"]
    client.get("/api/view?lens=personal")
    client.get("/api/view?lens=personal&all=1&pause=chatgpt-plus")
    with db.connect(local.db_path) as conn:
        after = conn.execute("SELECT COUNT(*) AS n FROM recommendation").fetchone()["n"]
    assert before == after


def test_the_personal_lens_without_plan_evidence_plans_nothing(local):
    archive(local, artificialanalysis.SOURCE, *september_board())
    body = TestClient(api.app).get("/api/view?lens=personal").json()
    assert all(s["state"] == "unknown" for s in body["subscriptions"])
    for plan in body["plans_by_patience"].values():
        assert all(slot["pick"] is None for slot in plan["roles"].values())
