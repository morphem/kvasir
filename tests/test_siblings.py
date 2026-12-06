"""The sibling bar: the page's static copy of the BlinkNeuron services list.

The list's owner is the table "Sibling bar" in xreal/brand-blinkneuron.md. The page keeps a copy,
because a strict CSP forbids fetching it at run time. SIBLINGS below is that copy in data form;
the first test pins the HTML to it, the second pins it to the brand file when that file exists.
"""

import pathlib
import re
from html.parser import HTMLParser

import pytest

ROOT = pathlib.Path(__file__).parents[1]
BRAND = ROOT.parent / "xreal" / "brand-blinkneuron.md"
CURRENT = "Kvasir"

# (name, URL, title text), in the order of the brand table. The wordmark row comes first.
SIBLINGS = [
    ("blinkneuron", "https://blinkneuron.eu", "BlinkNeuron home"),
    ("Kvasir", "https://kvasir.blinkneuron.eu", "Which AI agent to start, from live benchmarks"),
    ("Bifrost", "https://bifrost.blinkneuron.eu", "AI agent control planes, compared"),
    ("Edda", "https://edda.blinkneuron.eu", "Official AI Model Cards and System Cards"),
]


class _Bar(HTMLParser):
    """Collect the links inside <nav aria-label="BlinkNeuron services">."""

    def __init__(self):
        super().__init__()
        self.navs = 0
        self.depth = 0
        self.links: list[dict] = []
        self.link: dict | None = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "nav" and attrs.get("aria-label") == "BlinkNeuron services":
            self.navs += 1
            self.depth = 1
            return
        if not self.depth:
            return
        if tag == "nav":
            self.depth += 1
        if tag == "a":
            self.link = {**attrs, "text": ""}

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "a" and self.link is not None:
            self.links.append(self.link)
            self.link = None
        if tag == "nav":
            self.depth -= 1

    def handle_data(self, data):
        if self.link is not None:
            self.link["text"] += data


def _bar() -> _Bar:
    parser = _Bar()
    parser.feed((ROOT / "web" / "index.html").read_text(encoding="utf-8"))
    return parser


def test_the_sibling_bar_matches_the_list():
    """One bar; the wordmark links home first, then every service in order, this one current."""
    bar = _bar()
    assert bar.navs == 1
    found = [(a["text"].strip(), a.get("href"), a.get("title")) for a in bar.links]
    assert found == SIBLINGS
    current = [a["text"].strip() for a in bar.links if a.get("aria-current") == "page"]
    assert current == [CURRENT]


@pytest.mark.skipif(not BRAND.exists(), reason="xreal is not cloned next to this repository")
def test_the_list_matches_the_brand_table():
    """SIBLINGS is the brand file's table: names, URLs, title text and order."""
    text = BRAND.read_text(encoding="utf-8")
    section = text.split("## Sibling bar", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\|\s*(—|\d+)\s*\|\s*([^|]+?)\s*\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|$",
                      section, re.MULTILINE)
    assert rows and rows[0][0] == "—"
    assert [r[0] for r in rows[1:]] == [str(n) for n in range(1, len(rows))]
    table = [(re.sub(r"`|\s*\(wordmark\)", "", name), url, title) for _, name, url, title in rows]
    assert table == SIBLINGS
