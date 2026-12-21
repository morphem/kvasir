"""ChatGPT Plus · Codex CLI — which OpenAI models the Plus plan includes, and at which effort.

Inclusion is read from the Codex pricing page's markdown twin: the `CodexPlanFeatureMatrix`
(a `plus` value per feature row, models in "Models and multimodal") and the local-messages table
(a Plus column per model). Both must have the Plus column, the matrix must say the Codex CLI is
available on Plus, and together they must name at least MIN_ROWS models.

Effort comes from two documents on the same host, joined by rule (owner decision 2026-12-21,
which relaxed the EXP-02 rule that only plan-scoped prose may grant an effort):

- The model-selection guide (`/docs/model-selection.md`). Every "GPT-<version> <Name> · <Effort>"
  mention documents that effort for that model. The guide is not scoped to a plan; OpenAI
  documents Codex CLI efforts per model, not per plan. A guide with fewer than
  MIN_SELECTION_PAIRS model-effort pairs or MIN_SELECTION_MODELS models is a half read and is
  refused.
- The model page (`/docs/models.md`). Its per-model statements are a *reviewed extract*
  (EFFORT_EXTRACT): the source, its two sections, the capture date and the hash of those sections
  as reviewed. They apply only if the sections hash as reviewed and sit in a surface block
  (`<ContentModeSwitch ids=...>`) that includes `cli`.

Plus notes guard both. Every paragraph of the model page that names the Plus plan together with
an effort or reasoning term must be the set as reviewed (`plus_notes`), with the same surface
scope. A new or moved Plus note is a plan restriction nobody reviewed: no effort is granted, and
every Plus effort shows as "Check effort". A reviewed Plus limit (`plus_notes.limits`) clamps the
grant only if its surfaces include the CLI. The one reviewed limit (GPT-6.3 Astra at Light and
Medium on Plus) is scoped to the app and the web, so it is carried in the metadata and named on
the page, but it does not clamp the Codex CLI. The owner checked GPT-6.3 Astra at every effort in
the Codex CLI on Plus on 2026-12-21.
"""

from __future__ import annotations

import re

from ..naming import EFFORT_LABELS, model_key
from . import plans

SOURCE = "plan-chatgpt-plus"
PLAN = "chatgpt-plus"
CLIENT = "Codex CLI"
LABEL = "ChatGPT Plus · Codex CLI"
HOST = "learn.chatgpt.com"
URL = "https://learn.chatgpt.com/docs/pricing.md"
SITE_URL = "https://learn.chatgpt.com/docs/pricing"
MODELS_URL = "https://learn.chatgpt.com/docs/models.md"
MODELS_SITE_URL = "https://learn.chatgpt.com/docs/models"
MODEL_SELECTION_URL = "https://learn.chatgpt.com/docs/model-selection.md"
MODEL_SELECTION_SITE_URL = "https://learn.chatgpt.com/docs/model-selection"

MIN_ROWS = 5
MIN_MATRIX_MODELS = 3
# The 2026-12-21 guide names 16 distinct pairs over 4 models.
MIN_SELECTION_PAIRS = 10
MIN_SELECTION_MODELS = 3

# Reviewed on 2026-12-21 against the markdown twin of the model page. Only per-model statements
# about the efforts a client can select are here; generic advice ("Medium balances speed and
# depth") names no model and grants nothing. The 2026-12-14 review held the same three
# statements; the sections changed wording only ("ChatGPT Work on the web" became "ChatGPT on
# the web", and two sentences about the desktop app now say "Codex").
EFFORT_EXTRACT = {
    "source_url": MODELS_URL,
    "sections": ["Pick a reasoning effort", "Know when to use Max or Ultra"],
    "captured_on": "2026-12-21",
    # SHA-256 of the two sections, whitespace folded, joined by a newline (`_extract_hash`).
    "sha256": "2c089522d916a60ad56e6c9f1d134a60042a992271af531d7f7d47caf8771470",
    # The whole markdown twin as captured, for provenance only.
    "document_sha256": "56d3b7ae1dac1e8545cc143a48ccb1422c38939953afd160f6adec44e0e81aab",
    "statements": {
        "gpt-6.3-astra": {
            "efforts": ["low"],
            "quote": "For GPT-6.3 Astra, try **Light** (`low` in configuration) for a quick first pass.",
        },
        "gpt-6-astra": {
            "efforts": ["low"],
            "quote": "For GPT-6 Astra, start with **Light** (`low` in configuration).",
        },
        "gpt-6-luna": {
            "efforts": ["low", "medium", "high", "xhigh", "max"],
            "quote": "GPT-6 Luna supports reasoning efforts up to **Max**, but not **Ultra**.",
        },
    },
    "plus_notes": {
        # SHA-256 of every Plus effort note with its surface scope (`_plus_notes`).
        "sha256": "375dab31f7577fdceaeb685498f667580639d7ac96f7f5fd24db70d6fa41e7e4",
        "limits": {
            "gpt-6.3-astra": {
                "efforts": ["low", "medium"],
                "surfaces": ["app", "web"],
                "quote": "On Plus, the Astra options are **Light** and **Medium**.",
            },
        },
    },
}

_STATUS = {"available": "included", "limited": "included", "unavailable": "unavailable"}
_TOKEN = re.compile(r'\b(title|name|plus|id):\s*"([^"]*)"')
_SWITCH = re.compile(r'<ContentModeSwitch\b[^>]*\bids?="([^"]*)"[^>]*>(.*?)</ContentModeSwitch>', re.S)
_PLUS = re.compile(r"\bPlus\b")
_EFFORT_TERM = re.compile(r"\b(light|low|medium|high|max|ultra|effort|reasoning)\b", re.I)
# "GPT-6.3 Astra · Extra high". The effort word set is closed; another word is reported, not read.
_MENTION = re.compile(r"\b(GPT-\d+(?:\.\d+)?\s+[A-Z][a-z]+)\s*·\s*(Extra\s+high|[A-Za-z]+)", re.I)
_EFFORT_WORD = {"light": "low", "low": "low", "medium": "medium", "high": "high", "extra high": "xhigh", "max": "max"}


def _matrix(raw: str) -> tuple[list[tuple[str, str, str]], bool]:
    """(section, feature name, plus value) for each matrix row, and whether Plus is a column."""
    start = raw.find("<CodexPlanFeatureMatrix")
    if start < 0:
        raise ValueError("chatgpt-plus: no plan matrix — page changed")
    end = raw.find("/>", raw.find("sections:", start))
    block = raw[start : end if end > 0 else len(raw)]
    plans_part = block[: block.find("sections:")] if "sections:" in block else ""
    has_plus = 'id: "plus"' in plans_part
    rows, current_section, current_name = [], None, None
    for kind, value in _TOKEN.findall(block[len(plans_part) :]):
        if kind == "title":
            current_section = value
        elif kind == "name":
            current_name = value
        elif kind == "plus" and current_name is not None:
            rows.append((current_section or "", current_name, value))
            current_name = None
    return rows, has_plus


def _model_names(feature: str) -> list[str]:
    """"GPT-6.3 Astra and GPT-6.2 Sol" -> both; "GPT-6 Sol and Luna" -> GPT-6 Sol, GPT-6 Luna."""
    names, prefix = [], None
    for part in re.split(r"\s+and\s+|,\s*", feature):
        part = part.strip()
        found = re.match(r"(GPT-[\d.]+)\s+\S", part)
        if found:
            prefix = found.group(1)
            names.append(part)
        elif prefix and re.fullmatch(r"[A-Z][a-z]+", part):
            names.append(f"{prefix} {part}")
    return names


def _local_table(raw: str) -> dict[str, str]:
    """Model -> Plus estimate, from the local-messages table."""
    for block in re.findall(r"<TableWrapper.*?</TableWrapper>", raw, re.S):
        header = [re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<th[^>]*>(.*?)</th>", block, re.S)]
        if not header or header[0] != "Model" or "Plus" not in header:
            continue
        column = header.index("Plus")
        out = {}
        for tr in re.findall(r"<tr>(.*?)</tr>", block.split("<tbody", 1)[-1].split("</tbody>")[0], re.S):
            cells = [re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(cells) > column and cells[0].startswith("GPT-"):
                out[cells[0]] = cells[column]
        return out
    return {}


def _extract_hash(models_md: str) -> str:
    texts = [plans.squash(plans.section(models_md, name)) for name in EFFORT_EXTRACT["sections"]]
    return plans.sha256("\n".join(texts))


def _scopes(models_md: str) -> list[tuple[tuple[str, ...], str]]:
    """(surfaces, text) for each surface block, then ("*",) for the text outside every block."""
    blocks = [
        (tuple(sorted(found.group(1).split(","))), found.group(2))
        for found in _SWITCH.finditer(models_md)
    ]
    return [*blocks, (("*",), _SWITCH.sub("", models_md))]


def _sections_in_cli(models_md: str) -> bool:
    """Every reviewed section sits in a block whose surfaces include the CLI."""
    for name in EFFORT_EXTRACT["sections"]:
        heading = re.compile(rf"^#+\s*{re.escape(name)}\s*$", re.M)
        if not any("cli" in ids and heading.search(text) for ids, text in _scopes(models_md)):
            return False
    return True


def _plus_notes(models_md: str) -> list[str]:
    """Each paragraph that names the Plus plan and an effort term, prefixed with its surfaces."""
    notes = []
    for ids, text in _scopes(models_md):
        for paragraph in re.split(r"\n\s*\n", text):
            if _PLUS.search(paragraph) and _EFFORT_TERM.search(paragraph):
                notes.append(f"{','.join(ids)}|{plans.squash(paragraph)}")
    return sorted(notes)


def _selection(selection_md: str) -> tuple[dict[str, set[str]], list[str]]:
    """Model key -> efforts the guide names, and the effort words it used that are not efforts.

    Only text that reaches the CLI is read: outside every surface block, or in a block that
    includes `cli`.
    """
    found: dict[str, set[str]] = {}
    unread: set[str] = set()
    for ids, text in _scopes(selection_md):
        if "*" not in ids and "cli" not in ids:
            continue
        for name, word in _MENTION.findall(text):
            effort = _EFFORT_WORD.get(" ".join(word.lower().split()))
            if effort is None:
                unread.add(word)
                continue
            found.setdefault(model_key(" ".join(name.split())), set()).add(effort)
    pairs = sum(len(efforts) for efforts in found.values())
    if pairs < MIN_SELECTION_PAIRS or len(found) < MIN_SELECTION_MODELS:
        raise ValueError(
            f"chatgpt-plus: {pairs} model-effort pairs over {len(found)} models in the model-selection guide"
            " — page changed"
        )
    return found, sorted(unread)


def _cli_limit(key: str) -> list[str] | None:
    """The efforts a reviewed Plus limit allows for the CLI, or None if no limit reaches the CLI."""
    limit = EFFORT_EXTRACT["plus_notes"]["limits"].get(key)
    if limit is None or "cli" not in limit["surfaces"]:
        return None
    return limit["efforts"]


def _label(efforts) -> str:
    return ", ".join(EFFORT_LABELS[effort] for effort in efforts)


def parse(pricing_md: str, models_md: str, selection_md: str) -> tuple[list[dict], dict]:
    matrix, has_plus = _matrix(pricing_md)
    if not has_plus:
        raise ValueError("chatgpt-plus: the plan matrix has no Plus column — page changed")
    cli = [value for _, name, value in matrix if name == "Codex CLI"]
    if cli != ["available"]:
        raise ValueError("chatgpt-plus: the matrix does not say the Codex CLI is available on Plus")

    found: dict[str, dict] = {}
    matrix_models = 0
    for section_name, feature, value in matrix:
        if section_name != "Models and multimodal" or "GPT-" not in feature:
            continue
        status = _STATUS.get(value)
        if status is None:
            raise ValueError(f"chatgpt-plus: unknown Plus value {value!r} for {feature}")
        for name in _model_names(feature):
            matrix_models += 1
            found[model_key(name)] = {
                "name": name,
                "status": status,
                "section": "Feature availability · Models and multimodal",
                "conditions": "limited on Plus" if value == "limited" else "",
            }
    if matrix_models < MIN_MATRIX_MODELS:
        raise ValueError(f"chatgpt-plus: {matrix_models} models in the plan matrix — page changed")

    local = _local_table(pricing_md)
    if not local:
        raise ValueError("chatgpt-plus: no local-messages table with a Plus column — page changed")
    for name, estimate in local.items():
        key = model_key(name)
        listed = bool(estimate and estimate not in ("-", "—"))
        held = found.get(key)
        if held is not None:
            if (held["status"] == "included") != listed:
                raise ValueError(f"chatgpt-plus: the two tables disagree about {name} — refused")
            continue
        found[key] = {
            "name": name,
            "status": "included" if listed else "unavailable",
            "section": "Usage limits · local messages per five hours (Plus column)",
            "conditions": "",
        }
    if len(found) < MIN_ROWS:
        raise ValueError(f"chatgpt-plus: read {len(found)} models — page changed")

    selection, unread = _selection(selection_md)
    current = _extract_hash(models_md)
    in_cli = _sections_in_cli(models_md)
    notes = _plus_notes(models_md)
    notes_hash = plans.sha256("\n".join(notes))
    notes_reviewed = notes_hash == EFFORT_EXTRACT["plus_notes"]["sha256"]
    reviewed = current == EFFORT_EXTRACT["sha256"] and in_cli and notes_reviewed
    rows = []
    for key, info in sorted(found.items()):
        guide = selection.get(key, set()) if notes_reviewed else set()
        statement = EFFORT_EXTRACT["statements"].get(key) if reviewed else None
        stated = set(statement["efforts"]) if statement else set()
        efforts = [effort for effort in plans.LADDER if effort in guide | stated]
        limit = _cli_limit(key)
        if limit is not None:
            efforts = [effort for effort in efforts if effort in limit]
        basis = []
        if guide:
            basis.append(f"Model selection guide names {_label(e for e in plans.LADDER if e in guide)}")
        if statement:
            basis.append(f"Models page, reviewed {EFFORT_EXTRACT['captured_on']}: “{statement['quote']}”")
        rows.append(
            plans.row(
                PLAN, CLIENT, key, info["status"],
                efforts=efforts,
                efforts_basis="; ".join(basis) if efforts else "",
                source_name=info["name"],
                source_url=SITE_URL,
                section_name=info["section"],
                conditions=info["conditions"],
            )
        )
    meta = {
        "plan": PLAN,
        "client": CLIENT,
        "row_count": len(rows),
        "documents": [SITE_URL, MODELS_SITE_URL, MODEL_SELECTION_SITE_URL],
        "effort_extract": {
            "source_url": EFFORT_EXTRACT["source_url"],
            "sections": EFFORT_EXTRACT["sections"],
            "captured_on": EFFORT_EXTRACT["captured_on"],
            "sha256": EFFORT_EXTRACT["sha256"],
            "current_sha256": current,
            "reviewed": reviewed,
            "sections_in_cli": in_cli,
            "plus_notes_sha256": EFFORT_EXTRACT["plus_notes"]["sha256"],
            "current_plus_notes_sha256": notes_hash,
            "plus_notes_reviewed": notes_reviewed,
            "plus_limits": EFFORT_EXTRACT["plus_notes"]["limits"],
            "models": sorted(EFFORT_EXTRACT["statements"]),
            "model_selection": {
                "source_url": MODEL_SELECTION_SITE_URL,
                "sha256": plans.sha256(selection_md),
                "efforts": {key: [e for e in plans.LADDER if e in efforts] for key, efforts in sorted(selection.items())},
                "pairs": sum(len(efforts) for efforts in selection.values()),
                "unread_words": unread,
            },
        },
    }
    return rows, meta


async def fetch(client) -> tuple[list[dict], dict]:
    from ..failures import stage

    with stage("fetch"):
        pricing = await plans.get(client, URL, HOST)
        models = await plans.get(client, MODELS_URL, HOST)
        selection = await plans.get(client, MODEL_SELECTION_URL, HOST)
    return parse(pricing, models, selection)
