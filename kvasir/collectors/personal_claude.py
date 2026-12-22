"""Claude Pro · Claude Code — which Claude models the Pro plan includes, and at which effort.

Three public documents, read together, because none says it alone:

- the Pro plan article: Pro includes "Claude Code access" and a weekly limit that "applies
  across all models";
- the Fable article: "On Pro plans … all three models run on pay-as-you-go usage credits" — the
  explicit exception, so every Fable release is *extra charge*, never included;
- Claude Code's model configuration page (markdown twin): the `default` model on Pro, the
  provider table that resolves the `opus`, `sonnet` and `haiku` aliases on the Anthropic API, and
  the effort-level table.

The rule, pinned by tests: a model an alias resolves to on the Anthropic API is included on Pro,
because the plan states Claude Code access, its limit covers all models, and the only exception
it states is Fable. Its efforts are the effort table's row for it. Other models the effort table
names (selectable by full ID, with no statement about Pro) are *unknown*, never included.

The support articles sit behind an anti-bot service. A challenge page is refused (`plans.get`),
never retried around.
"""

from __future__ import annotations

import re

from ..htmlparse import text_lines
from ..naming import model_key
from . import plans

SOURCE = "plan-claude-pro"
PLAN = "claude-pro"
CLIENT = "Claude Code"
LABEL = "Claude Pro · Claude Code"
HOST = "code.claude.com"
URL = "https://code.claude.com/docs/en/model-config.md"
SITE_URL = "https://code.claude.com/docs/en/model-config"
SUPPORT_HOST = "support.claude.com"
PRO_URL = "https://support.claude.com/en/articles/8325606-what-is-the-pro-plan"
FABLE_URL = "https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan"

MIN_INCLUDED = 3

_FABLE_ON_PRO = re.compile(
    r"On Pro plans\b[^.]*\ball three models run on pay-as-you-go usage credits", re.I
)
_DEFAULT_ON_PRO = re.compile(r"^\*\s+\*\*Pro\b[^*]*\*\*:\s*defaults to (?P<model>[A-Z][\w .]+?)\s*$", re.M)
_AND_LATER = re.compile(r"^(?P<base>.+?)\s+and\s+later$", re.I)
_FAMILY_VERSION = re.compile(r"^(?P<family>[a-z]+)-(?P<version>\d+(?:\.\d+)*)$")
_HISTORY_ALIAS = re.compile(
    r"`(?P<alias>opus|sonnet)`\s+resolves to\s+(?P<model>[A-Z][\w .]+?)(?:\s+on\b|,|\.(?!\d)|$)"
)


def _names(cell: str) -> list[str]:
    """"Opus 4.7 and later, Sonnet 5 and later, and Haiku 5.5" -> each entry."""
    return [part.strip() for part in re.split(r",\s*(?:and\s+)?|\s+and\s+(?!later\b)", cell) if part.strip()]


def _version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _version_ge(actual: tuple[int, ...], floor: tuple[int, ...]) -> bool:
    width = max(len(actual), len(floor))
    return actual + (0,) * (width - len(actual)) >= floor + (0,) * (width - len(floor))


def _default_model_on_pro(markdown: str) -> str:
    """Default model key for Pro, from either the Account type table or the legacy bullet list."""
    default_section = plans.section(markdown, "`default` model setting")
    header, rows = plans.markdown_table(default_section.splitlines(), "Account type")
    if header and len(header) >= 2 and "default" in header[1].lower():
        for cells in rows:
            if len(cells) >= 2 and re.search(r"\bPro\b", cells[0]):
                lead = re.split(r"(?:,|\.(?!\d))", cells[1].strip(), maxsplit=1)[0].strip()
                if re.fullmatch(r"[A-Z][\w .]+", lead):
                    return model_key(lead)
    found = _DEFAULT_ON_PRO.search(default_section)
    if found:
        return model_key(found["model"])
    raise ValueError("claude-pro: no default model for Pro — page changed")


def _efforts_table(markdown: str) -> tuple[dict[str, list[str]], list[tuple[str, tuple[int, ...], list[str]]]]:
    body = plans.section(markdown, "Adjust effort level")
    header, rows = plans.markdown_table(body.splitlines(), "Model")
    if not header or len(header) < 2 or header[1].lower() != "levels":
        raise ValueError("claude-pro: no effort-level table — page changed")
    exact: dict[str, list[str]] = {}
    ranges: list[tuple[str, tuple[int, ...], list[str]]] = []
    for cells in rows:
        efforts = plans.efforts_in(cells[1] if len(cells) > 1 else "")
        for name in _names(cells[0]):
            if name.lower() == "fable models":
                exact["fable"] = efforts
                continue
            range_match = _AND_LATER.match(name)
            if range_match:
                base_key = model_key(range_match["base"])
                parsed = _FAMILY_VERSION.match(base_key)
                if not parsed:
                    raise ValueError(f"claude-pro: unreadable effort range {name!r} — page changed")
                ranges.append((parsed["family"], _version_tuple(parsed["version"]), efforts))
                exact[base_key] = efforts
                continue
            exact[model_key(name)] = efforts
    return exact, ranges


def _efforts_for(
    key: str,
    exact: dict[str, list[str]],
    ranges: list[tuple[str, tuple[int, ...], list[str]]],
) -> list[str]:
    if key in exact:
        return exact[key]
    parsed = _FAMILY_VERSION.match(key)
    if not parsed:
        return []
    family, version = parsed["family"], _version_tuple(parsed["version"])
    matched = [levels for f, floor, levels in ranges if f == family and _version_ge(version, floor)]
    return matched[-1] if matched else []


def _aliases(markdown: str) -> dict[str, str]:
    """Alias -> model key on the Anthropic API, from the provider table."""
    header, rows = plans.markdown_table(markdown.splitlines(), "Provider")
    columns = [cell.strip("`").lower() for cell in header]
    if not all(alias in columns for alias in ("opus", "sonnet", "haiku")):
        raise ValueError("claude-pro: no alias table — page changed")
    for cells in rows:
        if cells[0].strip() == "Anthropic API":
            return {alias: model_key(cells[columns.index(alias)]) for alias in ("opus", "sonnet", "haiku")}
    raise ValueError("claude-pro: the alias table has no Anthropic API row — page changed")


def _previous_aliases(markdown: str, current: dict[str, str]) -> dict[str, str]:
    """Immediate previous Anthropic API target for opus/sonnet from Version history.

    Claude Code still lets Pro users pin the previous generation by full model ID
    (for example `claude-opus-5-5` or `claude-sonnet-5-5`), and the Pro weekly limit covers
    all non-Fable models. Reading one generation back keeps them on the board during rollout.
    """
    try:
        body = plans.section(markdown, "Version history")
    except ValueError:
        return {}
    header, rows = plans.markdown_table(body.splitlines(), "Version")
    if not header or len(header) < 2:
        return {}
    previous: dict[str, str] = {}
    for cells in rows:
        if len(cells) < 2 or "Anthropic API" not in cells[1]:
            continue
        for match in _HISTORY_ALIAS.finditer(cells[1]):
            alias = match["alias"].lower()
            if alias in previous:
                continue
            key = model_key(match["model"])
            if key and key != current.get(alias):
                previous[alias] = key
        if len(previous) == 2:
            break
    return previous


def _article(raw: str) -> str:
    return " ".join(text_lines(raw))


def parse(config_md: str, pro_html: str, fable_html: str) -> tuple[list[dict], dict]:
    pro = _article(pro_html)
    if "Pro plan" not in pro or "Claude Code access" not in pro:
        raise ValueError("claude-pro: the Pro plan article does not state Claude Code access")
    fable = _article(fable_html)
    if not _FABLE_ON_PRO.search(fable):
        raise ValueError("claude-pro: the Fable article has no Pro statement — page changed")

    default_key = _default_model_on_pro(config_md)
    aliases = _aliases(config_md)
    efforts, effort_ranges = _efforts_table(config_md)
    if default_key not in aliases.values():
        raise ValueError("claude-pro: the Pro default is not one of the alias models — refused")

    rows = []
    included = set()
    for alias, key in sorted(aliases.items(), key=lambda item: item[1]):
        if key in included:
            continue
        if key.startswith("fable"):
            raise ValueError("claude-pro: an alias resolves to Fable, which Pro bills extra — refused")
        included.add(key)
        levels = _efforts_for(key, efforts, effort_ranges)
        rows.append(
            plans.row(
                PLAN, CLIENT, key, "included",
                efforts=levels,
                efforts_basis="Effort-level table, model configuration" if levels else "",
                source_name=f"`{alias}` alias on the Anthropic API",
                source_url=SITE_URL,
                section_name="Model aliases · Adjust effort level",
                conditions="the Pro default" if key == default_key else "",
            )
        )
    if len(included) < MIN_INCLUDED:
        raise ValueError(f"claude-pro: {len(included)} included models — page changed")
    for alias, key in sorted(_previous_aliases(config_md, aliases).items(), key=lambda item: item[1]):
        if key in included or key.startswith("fable"):
            continue
        levels = _efforts_for(key, efforts, effort_ranges)
        if not levels:
            continue
        included.add(key)
        rows.append(
            plans.row(
                PLAN, CLIENT, key, "included",
                efforts=levels,
                efforts_basis="Effort-level table, model configuration",
                source_name=f"previous `{alias}` alias on the Anthropic API",
                source_url=SITE_URL,
                section_name="Version history · Adjust effort level",
                conditions="previous alias version; selectable by full model ID",
            )
        )
    rows.append(
        plans.row(
            PLAN, CLIENT, "fable", "extra_charge",
            efforts=efforts.get("fable", []),
            family=True,
            source_name="Fable models",
            source_url=FABLE_URL,
            section_name="Fable models on your plan",
            conditions="pay-as-you-go usage credits from the first request",
        )
    )
    for key, levels in sorted(efforts.items()):
        if key == "fable" or key in included:
            continue
        rows.append(
            plans.row(
                PLAN, CLIENT, key, "unknown",
                efforts=levels,
                source_name=key,
                source_url=SITE_URL,
                section_name="Adjust effort level",
                conditions="selectable by model ID; no statement about Pro",
            )
        )
    meta = {
        "plan": PLAN,
        "client": CLIENT,
        "row_count": len(rows),
        "default_model": default_key,
        "documents": [PRO_URL, FABLE_URL, SITE_URL],
    }
    return rows, meta


async def fetch(client) -> tuple[list[dict], dict]:
    from ..failures import stage

    with stage("fetch"):
        config = await plans.get(client, URL, HOST)
        pro = await plans.get(client, PRO_URL, SUPPORT_HOST)
        fable = await plans.get(client, FABLE_URL, SUPPORT_HOST)
    return parse(config, pro, fable)
