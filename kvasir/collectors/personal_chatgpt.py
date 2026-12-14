"""ChatGPT Plus · Codex CLI — which OpenAI models the Plus plan includes, and at which effort.

Inclusion is read from the Codex pricing page's markdown twin: the `CodexPlanFeatureMatrix`
(a `plus` value per feature row, models in "Models and multimodal") and the local-messages table
(a Plus column per model). Both must have the Plus column, the matrix must say the Codex CLI is
available on Plus, and together they must name at least MIN_ROWS models.

Effort is not in a table anywhere. The model page's per-model effort lists live only in the
JavaScript of an illustrative picker ("Selections in this preview don't change your ChatGPT
settings"), which is not evidence about the CLI and is never read. The prose states an effort for
three models only, so those statements are a *reviewed extract* (EFFORT_EXTRACT): the source,
its two sections, the capture date and the hash of those sections as reviewed. Each run reads
the page again and hashes the same sections. While the hash matches, the statements apply; when
the sections change, no statement applies until someone reviews them again, and every Plus
effort shows as "Check effort". An effort without a statement is never granted.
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

# Reviewed on 2026-12-14 against the markdown twin of the model page. Only per-model statements
# about the efforts a client can select are here; generic advice ("Medium balances speed and
# depth") names no model and grants nothing.
EFFORT_EXTRACT = {
    "source_url": MODELS_URL,
    "sections": ["Pick a reasoning effort", "Know when to use Max or Ultra"],
    "captured_on": "2026-12-14",
    # SHA-256 of the two sections, whitespace folded, joined by a newline (`_extract_hash`).
    "sha256": "2e0b953d29ebf41aa975d7dceefb996a8e7c938376deea7d96db164132615dc5",
    # The whole markdown twin as captured, for provenance only.
    "document_sha256": "06a26a7b5cceb379316b3acee52f7df074326d3f08fcd14a4846bf29803ddf19",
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
}

_STATUS = {"available": "included", "limited": "included", "unavailable": "unavailable"}
_TOKEN = re.compile(r'\b(title|name|plus|id):\s*"([^"]*)"')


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
    reviewed = current == EFFORT_EXTRACT["sha256"]
    rows = []
    for key, info in sorted(found.items()):
        statement = EFFORT_EXTRACT["statements"].get(key) if reviewed else None
        rows.append(
            plans.row(
                PLAN, CLIENT, key, info["status"],
                efforts=statement["efforts"] if statement else [],
                efforts_basis=(
                    f"Reviewed extract of {EFFORT_EXTRACT['captured_on']}: “{statement['quote']}”"
                    if statement else ""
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
