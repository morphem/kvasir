"""ChatGPT Plus · Codex CLI — which OpenAI models the Plus plan includes, and at which effort.

Inclusion is read from the Codex pricing page's markdown twin: the `CodexPlanFeatureMatrix`
(a `plus` value per feature row, models in "Models and multimodal") and the local-messages table
(a Plus column per model). Both must have the Plus column, the matrix must say the Codex CLI is
available on Plus, and together they must name at least MIN_ROWS models.

Effort is not in a table for any plan. The model page's per-model effort lists live only in the
JavaScript of an illustrative picker, which is not evidence about the CLI and is never read. The
prose states an effort for three models only, so those statements are a *reviewed extract*
(EFFORT_EXTRACT): the source, its two sections, the capture date and the hash of those sections
as reviewed. Each run reads the page again and checks three things:

- the two sections hash as reviewed;
- both sections sit in a surface block (`<ContentModeSwitch ids=...>`) that includes `cli` —
  a statement scoped to the app or the web says nothing about the Codex CLI;
- every paragraph that names the Plus plan together with an effort or reasoning term is the set
  as reviewed (`plus_notes`), with the same surface scope. A new or moved Plus note is a plan
  restriction nobody reviewed.

If any check fails, no statement applies, and every Plus effort shows as "Check effort". An
effort without a statement is never granted. A reviewed Plus limit (`plus_notes.limits`) is
applied to the grant on every surface, even where its block excludes the CLI: an effort that
the documents withhold from Plus anywhere is not granted to Plus here.

The model-selection guide (`/docs/model-selection.md`) is not read. Its Model · Effort tables
are recommendations for no particular plan ("Availability, tools, reasoning settings, and usage
limits differ by product and model version"). They name GPT-6.3 Astra at Extra high and Max,
which the model page withholds from Plus in the app and on the web.
"""

from __future__ import annotations

import re

from ..naming import model_key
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

MIN_ROWS = 5
MIN_MATRIX_MODELS = 3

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


def _grant(key: str) -> list[str]:
    """A statement's efforts, less any effort a reviewed Plus limit withholds."""
    efforts = EFFORT_EXTRACT["statements"][key]["efforts"]
    limit = EFFORT_EXTRACT["plus_notes"]["limits"].get(key)
    return [effort for effort in efforts if limit is None or effort in limit["efforts"]]


def parse(pricing_md: str, models_md: str) -> tuple[list[dict], dict]:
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

    current = _extract_hash(models_md)
    in_cli = _sections_in_cli(models_md)
    notes = _plus_notes(models_md)
    notes_hash = plans.sha256("\n".join(notes))
    notes_reviewed = notes_hash == EFFORT_EXTRACT["plus_notes"]["sha256"]
    reviewed = current == EFFORT_EXTRACT["sha256"] and in_cli and notes_reviewed
    rows = []
    for key, info in sorted(found.items()):
        statement = EFFORT_EXTRACT["statements"].get(key) if reviewed else None
        efforts = _grant(key) if statement else []
        rows.append(
            plans.row(
                PLAN, CLIENT, key, info["status"],
                efforts=efforts,
                efforts_basis=(
                    f"Reviewed extract of {EFFORT_EXTRACT['captured_on']}: “{statement['quote']}”"
                    if efforts else ""
                ),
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
        "documents": [SITE_URL, MODELS_SITE_URL],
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
        },
    }
    return rows, meta


async def fetch(client) -> tuple[list[dict], dict]:
    from ..failures import stage

    with stage("fetch"):
        pricing = await plans.get(client, URL, HOST)
        models = await plans.get(client, MODELS_URL, HOST)
    return parse(pricing, models)
