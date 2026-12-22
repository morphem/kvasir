"""Capture every Kvasir tab with a local archive of saved readings, and check the page contracts.

Besides the screens: the five panels, the legacy #value and #drift links, the first pick in
view on a 390 x 844 phone, a ?model= link that keeps the default verdict, and a cold start
(Artificial Analysis read, Copilot not yet) that names no model.
"""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from itertools import product
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from kvasir import db
from kvasir.collectors import (
    aa_agents,
    artificialanalysis,
    copilot,
    livenerf,
    personal_chatgpt,
    personal_claude,
    personal_google,
    stupidlevel,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
VIEWPORTS = ((1920, 1080), (1280, 800), (390, 844))
PANELS = ["map", "budget", "agents", "models", "method"]


def seed_archive(db_path: str, cold: bool = False) -> None:
    """Every saved reading; `cold` stops at Artificial Analysis, before Copilot is read."""
    db.init(db_path)
    records, version = artificialanalysis.parse_release(
        (FIXTURES / "artificialanalysis-model-page.html").read_text(encoding="utf-8")
    )
    rows, _ = artificialanalysis.fold(list(records.values()))
    readings = [
        (artificialanalysis.SOURCE, rows, {"benchmark_version": version, "row_count": len(rows)})
    ]
    for collector, filename in () if cold else (
        (copilot, "copilot-models-and-pricing.html"),
        (stupidlevel, "stupidlevel-scores.json"),
        (aa_agents, "artificialanalysis-coding-agents.html"),
        (livenerf, "livenerf-readme.md"),
    ):
        rows, meta = collector.parse((FIXTURES / filename).read_text(encoding="utf-8"))
        readings.append((collector.SOURCE, rows, meta))

    if not cold:
        for collector, args in (
            (
                personal_chatgpt,
                (
                    (FIXTURES / "plan-codex-pricing.md").read_text(encoding="utf-8"),
                    (FIXTURES / "plan-codex-models.md").read_text(encoding="utf-8"),
                    (FIXTURES / "plan-codex-model-selection.md").read_text(encoding="utf-8"),
                ),
            ),
            (
                personal_claude,
                (
                    (FIXTURES / "plan-claude-model-config.md").read_text(encoding="utf-8"),
                    (FIXTURES / "plan-claude-pro.html").read_text(encoding="utf-8"),
                    (FIXTURES / "plan-claude-fable.html").read_text(encoding="utf-8"),
                ),
            ),
            (
                personal_google,
                ((FIXTURES / "plan-antigravity-models.md").read_text(encoding="utf-8"),),
            ),
        ):
            rows, meta = collector.parse(*args)
            readings.append((collector.SOURCE, rows, meta))

    for source, rows, meta in readings:
        started = db.now_iso()
        snapshot, changed = db.archive(db_path, source, rows, meta)
        db.log_run(db_path, source, started, True, changed, len(rows), None, snapshot)


@contextmanager
def serve(data_dir: str):
    env = dict(os.environ, KVASIR_AUTOSTART="0", KVASIR_DATA_DIR=data_dir)
    with socket.socket() as listener:
        # Keep the OS-assigned port reserved until Uvicorn inherits the socket.
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        fd = listener.fileno()
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "kvasir.api:app", "--fd", str(fd)],
            cwd=ROOT, env=env, pass_fds=(fd,),
        )
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def check_contracts(page: Page, url: str, output: Path, suffix: str, width: int, height: int, report) -> None:
    """What the screens cannot show by themselves, checked in the same browser."""
    page.goto(f"{url}/?check=top")
    page.locator("#version-link").wait_for()
    page.evaluate("window.scrollTo(0, 0)")
    panels = page.get_by_role("tab").evaluate_all("tabs => tabs.map(t => t.dataset.panel)")
    if panels != PANELS:
        report(f"Panels are {panels}, expected {PANELS}.")
    page.locator(".gloss-mark").focus()
    page.locator("#kvasir-myth").wait_for()
    page.keyboard.press("Escape")
    page.locator("#kvasir-myth").wait_for(state="hidden")
    page.locator(".gloss-mark").blur()
    page.emulate_media(forced_colors="active")
    if page.locator(".prism").is_visible():
        report("The prism is visible in forced colors.")
    page.emulate_media(forced_colors="none")
    for lens in ("organisation", "personal"):
        if lens == "personal":
            page.goto(f"{url}/?lens=personal")
            page.locator("#plan-tabs input[type=checkbox]").first.wait_for()
            if page.locator("#plan-tabs input:checked").count() != 3:
                report(f"Personal deck must show 3 checked subscriptions at {suffix}.")
            if page.locator("#tier-tabs").is_visible():
                report(f"Personal deck shows the credit tiers at {suffix}.")
            page.locator("#version-link").wait_for()
        page.evaluate("window.scrollTo(0, 0)")
        if page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"):
            report(f"{lens} overflows at {suffix}.")
        if page.locator("#freshness .retired").count() or page.locator("#freshness-all .retired").count() != 1:
            report(f"{lens} must show the archive only in Sources.")
        # The answer names every pick with its effort, so it is what the first screen must hold.
        box = page.locator("#answer").bounding_box()
        if box is None or box["y"] < 0 or box["y"] + box["height"] > height:
            report(f"The {lens} answer is outside {suffix}: {box}.")
        name = "verdict-first" if lens == "organisation" else "personal-first"
        path = output / f"{name}-{suffix}.png"
        page.screenshot(path=path, animations="disabled")
        print(path.name, box)

    # Old links: #value opens Map with the ladder unfolded, #drift opens Method at Archived drift.
    page.goto(f"{url}/?check=value#value")
    page.locator("#version-link").wait_for()
    if not page.locator('section[data-panel="map"]').is_visible():
        report("#value did not open the Map panel.")
    if page.locator("#ladder-fold").get_attribute("open") is None:
        report("#value did not unfold the value ladder.")
    page.goto(f"{url}/?check=drift#drift")
    page.locator("#version-link").wait_for()
    if not page.locator('section[data-panel="method"]').is_visible():
        report("#drift did not open the Method panel.")
    page.locator("#archived-drift").wait_for()
    page.wait_for_function(
        "() => { const r = document.querySelector('#archived-drift').getBoundingClientRect();"
        " return r.top >= 0 && r.top < innerHeight; }",
        timeout=5_000,
    )
    path = output / f"legacy-drift-{suffix}.png"
    page.screenshot(path=path, animations="disabled")
    print(path.name)

    # A ?model= link never opens the full board by itself.
    for key in ("no-such-model", page.evaluate(
        "fetch('/api/view').then(r => r.json()).then(v => (v.excluded[0] || {}).key || null)"
    )):
        if key is None:
            continue
        page.goto(f"{url}/?model={key}")
        page.locator("#version-link").wait_for()
        if page.locator("#toggle-all").get_attribute("aria-pressed") != "false":
            report(f"?model={key} opened the full board.")
        if not page.locator("#model-note").is_visible():
            report(f"?model={key} shows no note.")

    # Jump from a verdict card to the Map and compare two variants side by side.
    page.goto(f"{url}/?check=compare")
    page.locator("#version-link").wait_for()
    page.locator('#section-tabs [data-panel="budget"]').click()
    page.locator("#verdicts .pick-jump").first.click()
    if not page.locator('section[data-panel="map"]').is_visible():
        report("Card jump did not open the Map panel.")
    page.locator("#chart-detail").wait_for()
    page.locator("#detail-pin").click()
    page.locator('#section-tabs [data-panel="models"]').click()
    page.locator('#models tbody .pin-btn[data-pin="compare"]').first.click()
    page.locator("#compare").wait_for()
    overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1")
    if overflow:
        report(f"Comparison overflows horizontally at {width}x{height}.")
    page.locator("#compare").scroll_into_view_if_needed()
    path = output / f"compare-{suffix}.png"
    page.screenshot(path=path, animations="disabled")
    print(path.name)
    page.locator('#compare [data-action="clear-compare"]').click()
    if page.locator("#compare").is_visible():
        report("Clear comparison did not hide #compare.")

    # Personal lens: switch to Personal, open Subscriptions, verify zero credits & pause works.
    page.goto(f"{url}/?lens=personal#budget")
    page.locator("#version-link").wait_for()
    page.locator("#subscriptions").wait_for()
    if page.locator("#verdict-change").is_visible():
        report("Personal lens showed the organisation verdict log.")
    tab_label = page.locator('#section-tabs [data-panel="budget"]').text_content() or ""
    if "Subscriptions" not in tab_label:
        report(f"Personal budget tab label is {tab_label!r}, expected Subscriptions.")
    if page.locator(".sub-card").count() != 3:
        report(f"Expected 3 subscription cards in Personal, found {page.locator('.sub-card').count()}.")
    overflow_p = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1")
    if overflow_p:
        report(f"Personal Subscriptions overflows horizontally at {width}x{height}.")
    path = output / f"personal-{suffix}.png"
    page.screenshot(path=path, animations="disabled")
    print(path.name)
    # Pause one plan and confirm the button toggles cleanly.
    pause_btn = page.locator("#subscriptions [data-pause]").first
    pause_btn.click()
    page.wait_for_function(
        "() => document.querySelector('#subscriptions [data-pause]')?.getAttribute('aria-pressed') === 'true'",
        timeout=5_000,
    )
    # The deck switch follows the card, and the choice survives a reload but not the address.
    first = page.locator("#subscriptions [data-pause]").first.get_attribute("data-pause")
    deck_box = page.locator(f'#plan-tabs input[value="{first}"]')
    if deck_box.is_checked():
        report("The deck switch did not follow a pause from the Subscriptions card.")
    if "pause" in page.url:
        report("A paused plan reached the address.")
    page.reload()
    page.locator("#plan-tabs input[type=checkbox]").first.wait_for()
    if page.locator(f'#plan-tabs input[value="{first}"]').is_checked():
        report("A paused plan was not remembered across a reload.")
    # Uncheck every plan from the deck: the page names the reason the roles are empty.
    checked = page.locator("#plan-tabs input:checked").evaluate_all("boxes => boxes.map(b => b.value)")
    for value in checked:
        page.locator("#plan-tabs label").filter(has=page.locator(f'input[value="{value}"]')).click()
        # Wait for the answer: the card in Subscriptions is redrawn from the server's state.
        page.wait_for_function(
            "v => document.querySelector(`#subscriptions [data-pause=\"${v}\"]`)?.getAttribute('aria-pressed') === 'true'",
            arg=value,
            timeout=5_000,
        )
    page.wait_for_function(
        "() => (document.querySelector('#verdict-sub')?.textContent || '').includes('Select at least one subscription')",
        timeout=5_000,
    )
    if "Select at least one subscription" not in (page.locator("#subscriptions").text_content() or ""):
        report("The Subscriptions tab did not say to select at least one subscription.")
    page.locator("#plan-tabs").scroll_into_view_if_needed()
    path = output / f"personal-none-{suffix}.png"
    page.screenshot(path=path, animations="disabled")
    print(path.name)
    # Organisation is untouched by the Personal choice.
    page.goto(f"{url}/")
    page.locator("#tier-tabs input").first.wait_for()
    if page.locator("#plan-tabs").is_visible():
        report("Organisation shows the Personal subscriptions switch.")
    # Leave the next capture on the default panel.
    page.evaluate("localStorage.clear()")


def check_cold_start(browser, url: str, output: Path, report) -> None:
    page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
    try:
        page.on("pageerror", lambda error: report(f"Page error on cold start. {error}"))
        page.goto(url)
        page.locator("#verdicts .card").first.wait_for()
        text = page.locator("#verdict-sub").text_content() or ""
        if not page.locator("#freshness .stale").count():
            report("Cold start did not show the missing live sources above the verdict.")
        if "Waiting for GitHub Copilot" not in text:
            report(f"Cold start does not say it is waiting for Copilot: {text!r}.")
        if page.locator("#verdicts .pick-effort").count():
            report("Cold start names a model.")
        path = output / "cold-start-390x844.png"
        page.screenshot(path=path, animations="disabled")
        print(path.name)
    finally:
        page.close()


# Clicks the centre of every point and lists those that opened another variant.
CLICK_EVERY_POINT = """() => {
  const wrong = [];
  document.querySelector('#scatter').scrollIntoView({ block: 'center' });
  const ids = [...document.querySelectorAll('#scatter g.pt')].map(g => g.dataset.id);
  for (const id of ids) {
    const find = () => document.querySelector(`#scatter g.pt[data-id="${CSS.escape(id)}"] .hit`);
    const box = find().getBoundingClientRect();
    const [clientX, clientY] = [box.x + box.width / 2, box.y + box.height / 2];
    // What the browser would hit there, which can be a neighbour drawn on top.
    document.elementFromPoint(clientX, clientY)?.dispatchEvent(
      new MouseEvent('click', { bubbles: true, clientX, clientY }));
    const open = document.querySelector('#chart-detail #detail-pin')?.dataset.id;
    if (open !== id) wrong.push(`${id} opened ${open}`);
  }
  return wrong;
}"""


# Every accent used as text, against what is painted behind it: the page, a panel and its own tint.
LOW_CONTRAST = """() => {
  const canvas = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = colour => {
    canvas.clearRect(0, 0, 1, 1); canvas.fillStyle = colour; canvas.fillRect(0, 0, 1, 1);
    const d = canvas.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const light = c => {
    const [r, g, b] = c.slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b;
  };
  const low = new Set();
  document.querySelectorAll('.tier-chip, .badge, .pick-effort, .role-mode, .note, .cyan, .violet, .sky, .text-link, .model-name, .panel-notes p, .method-card p')
    .forEach(el => {
      if (!el.getClientRects().length) return;
      const layers = [];
      for (let n = el; n; n = n.parentElement) layers.push(rgba(getComputedStyle(n).backgroundColor));
      const ground = layers.reverse().reduce((under, layer) => over(layer, under), [255, 255, 255, 1]);
      const [a, b] = [light(over(rgba(getComputedStyle(el).color), ground)), light(ground)].sort((x, y) => y - x);
      const ratio = (a + .05) / (b + .05);
      if (ratio < 4.5) low.add(`${el.className} ${ratio.toFixed(2)}`);
    });
  return [...low];
}"""


def check_interactions(url: str) -> None:
    """What a still screen cannot show: motion, pointer, focus, scroll position and layout shift."""
    errors = []

    def report(message):
        errors.append(message)
        print(message, file=sys.stderr)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()

        def open_page(width=1280, height=800, clock=False, path="/"):
            page = browser.new_page(viewport={"width": width, "height": height})
            page.set_default_timeout(15_000)
            page.on("pageerror", lambda error: report(f"Page error. {error}"))
            if clock:
                page.clock.install()
            page.goto(f"{url}{path}")
            page.locator("#version-link").wait_for()
            return page

        try:
            page = open_page()
            shift = page.evaluate(
                """() => new Promise(done => {
                  let sum = 0;
                  new PerformanceObserver(list => list.getEntries().forEach(e => {
                    if (!e.hadRecentInput) sum += e.value;
                  })).observe({ type: 'layout-shift', buffered: true });
                  setTimeout(() => done(sum), 400);
                })"""
            )
            if shift > 0.1:
                report(f"The board pushes the page down while it loads: layout shift {shift:.3f}.")
            if page.locator("#key-market").is_visible():
                report("The legend names the rest of the market while it is not drawn.")
            travelling = page.evaluate(
                """() => {
                  const points = () => [...document.querySelectorAll('#scatter g.pt')];
                  const before = new Map(points().map(g => [g.dataset.id, g.dataset.x]));
                  document.querySelector('#map-tabs input[value=time]').click();
                  document.querySelector('#scatter').getBoundingClientRect();
                  const moved = points().filter(
                    g => before.has(g.dataset.id) && before.get(g.dataset.id) !== g.dataset.x);
                  const travelling = moved.filter(g => g.getAnimations().length);
                  return [travelling.length, moved.length];
                }"""
            )
            if not travelling[1] or travelling[0] < travelling[1]:
                report(f"{travelling[0]} of {travelling[1]} points travel when the chart changes.")
            page.evaluate("document.querySelector('#map-tabs input[value=cost]').click()")
            # A switch before the last cross-fade drew a frame: the cut fade must not be an error.
            unhandled = page.evaluate(
                """async () => {
                  const reasons = [];
                  addEventListener('unhandledrejection', event => reasons.push(String(event.reason)));
                  for (const pace of ['fast', 'any', 'fast', 'any', 'balanced']) {
                    document.querySelector(`input[name=patience][value=${pace}]`).click();
                  }
                  await new Promise(done => setTimeout(done, 800));
                  return reasons;
                }"""
            )
            if unhandled:
                report(f"Fast switching leaves {len(unhandled)} unhandled errors: {unhandled[0]}")
            wrong = page.evaluate(CLICK_EVERY_POINT)
            if wrong:
                report(f"A click opens a neighbour: {wrong}.")

            page.reload()
            page.locator("#version-link").wait_for()
            page.locator("#scatter").evaluate("el => el.scrollIntoView({ block: 'center' })")
            dot = page.locator("#scatter g.pt:has(.pick) .hit").first
            dot.hover()
            page.locator("#scatter-tip").wait_for()
            frame = page.locator("#scatter").bounding_box()
            page.mouse.move(frame["x"] + 2, frame["y"] + 2)
            if page.locator("#scatter-tip").is_visible():
                report("The tooltip stays after the pointer leaves the point.")
            dot.focus()
            page.keyboard.press("Enter")
            if not page.evaluate("document.activeElement.matches('#scatter .hit')"):
                report("Enter on a point loses the keyboard focus.")
            page.wait_for_timeout(700)
            if page.locator("#detail-title").bounding_box()["y"] > 800:
                report("The detail of a clicked point opens below the screen.")

            page.locator('#section-tabs [data-panel="models"]').click()
            wide = page.locator("#models").evaluate("t => t.scrollWidth - t.parentElement.clientWidth")
            if wide > 0:
                report(f"All models is {wide} px too wide for a 1280 px screen.")
            page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            page.locator('#section-tabs [data-panel="method"]').click()
            gap = page.evaluate(
                """() => document.querySelector('section[data-panel=method]').getBoundingClientRect().top
                       - document.querySelector('#section-tabs').getBoundingClientRect().bottom"""
            )
            if gap < 0:
                report(f"A tab opened {-gap:.0f} px below its top.")
            page.evaluate("window.scrollTo(0, 0)")
            page.locator("#verdicts .pick-jump").first.click()
            page.wait_for_timeout(900)
            chart = page.locator("#scatter").bounding_box()
            if chart["y"] < 0 or chart["y"] > 400:
                report(f"The jump from a card leaves the chart at {chart['y']:.0f} px.")
            page.close()

            for path in ("/", "/?lens=personal"):
                page = open_page(path=path)
                for theme in ("dark", "light"):
                    page.emulate_media(color_scheme=theme)
                    for panel in PANELS:
                        page.locator(f'#section-tabs [data-panel="{panel}"]').click()
                        low = page.evaluate(LOW_CONTRAST)
                        if low:
                            report(f"Text under 4.5:1 on {panel} at {path} in {theme}: {low}.")
                # A model named in a table opens its card on Edda.
                unnamed = page.evaluate(
                    """() => ['#budget-table', '#subscriptions-roles', '#agents', '#models']
                      .flatMap(id => [...document.querySelectorAll(`${id} tbody tr`)]
                        .filter(row => !row.querySelector('.model-name') && !row.textContent.includes('No pick'))
                        .map(row => `${id} ${row.cells[0].textContent.trim()}`))"""
                )
                if unnamed:
                    report(f"Rows without a model name that links to its card at {path}: {unnamed[:4]}.")
                if page.locator("#method .method-card").count() != 6:
                    report(f"Method does not show its six rules at {path}.")
                # Their score is agentic, their cost and time are not: the page has to say so.
                if "still come from the Intelligence Index runs" not in " ".join(
                    page.locator("#method").text_content().split()
                ):
                    report(f"Method does not say where the subagent's cost and time come from at {path}.")
                page.close()

            page = open_page(clock=True)
            dot = page.locator("#scatter g.pt:has(.pick) .hit").first
            dot.focus()
            with page.expect_response(lambda response: "/api/view" in response.url):
                page.clock.run_for(5 * 60 * 1000 + 100)
            page.wait_for_timeout(300)
            if not page.locator("#scatter-tip").is_visible() or not page.evaluate(
                "document.activeElement.matches('#scatter .hit')"
            ):
                report("A refresh with nothing new takes the focus or the tooltip away.")
            page.close()

            page = open_page(390, 844)
            hidden = page.evaluate(
                """() => {
                  const frame = document.querySelector('.scatter-wrap').getBoundingClientRect();
                  return [...document.querySelectorAll('#scatter g.pt:has(.pick) .hit')].filter(hit => {
                    const x = hit.getBoundingClientRect().x;
                    return x < frame.left || x > frame.right;
                  }).length;
                }"""
            )
            if hidden:
                report(f"The phone chart opens with {hidden} picks outside its frame.")
            page.close()
        finally:
            browser.close()
    if errors:
        raise SystemExit(f"The interaction check found {len(errors)} errors.")
    print("Interactions: all contracts hold.")


def capture_tabs(page: Page, output: Path, suffix: str) -> None:
    # The version button appears after the board and changelog load.
    page.locator("#version-link").wait_for()
    # The top of the page first: the sibling bar, the tiers and the freshness chips.
    page.evaluate("window.scrollTo(0, 0)")
    path = output / f"top-{suffix}.png"
    page.screenshot(path=path, animations="disabled")
    print(path.name)
    tablist = page.get_by_role("tablist")
    tabs = tablist.get_by_role("tab")
    tabs.first.wait_for()
    tab_height = tablist.evaluate("tablist => tablist.offsetHeight")
    for tab in tabs.all():
        tab.click()
        tab_id = tab.get_attribute("id")
        panel = page.locator(f'[role="tabpanel"][aria-labelledby="{tab_id}"]:not([hidden])')
        panel.wait_for()
        # Leave space for the sticky tab bar above the panel.
        panel.evaluate(
            """(panel, tabHeight) => window.scrollTo(
                0, window.scrollY + panel.getBoundingClientRect().top - tabHeight - 12
            )""",
            tab_height,
        )
        name = tab.get_attribute("data-panel")
        path = output / f"{name}-{suffix}.png"
        page.screenshot(path=path, animations="disabled")
        print(path.name)


def capture(url: str, output: Path, cold_url: str | None = None, themes=("light", "dark")) -> None:
    errors = []

    def report(message):
        errors.append(message)
        print(message, file=sys.stderr)

    def check_console(message):
        if message.type == "error":
            report(f"Console error. {message.text}")

    def check_response(response):
        if response.status >= 400:
            report(f"HTTP {response.status} for {response.url}")

    def local_only(route):
        if route.request.url.startswith(f"{url}/"):
            route.continue_()
        else:
            route.abort()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for (width, height), theme in product(VIEWPORTS, themes):
                page = browser.new_page(
                    viewport={"width": width, "height": height},
                    color_scheme=theme,
                    reduced_motion="reduce",
                    service_workers="block",
                )
                try:
                    page.route("**/*", local_only)
                    page.set_default_timeout(15_000)
                    page.on("console", check_console)
                    page.on("pageerror", lambda error: report(f"Page error. {error}"))
                    page.on("response", check_response)
                    # The verdict log is read after the board; a check that moves on cancels it.
                    page.on(
                        "requestfailed",
                        lambda request: None
                        if "/api/recommendations" in request.url and request.failure == "net::ERR_ABORTED"
                        else report(f"Request failed. {request.url} ({request.failure})"),
                    )
                    suffix = f"{theme}-{width}x{height}"
                    check_contracts(page, url, output, suffix, width, height, report)
                    page.goto(url)
                    capture_tabs(page, output, suffix)
                finally:
                    page.close()
            if cold_url:
                check_cold_start(browser, cold_url, output, report)
        finally:
            browser.close()

    if errors:
        raise SystemExit(f"The screen check found {len(errors)} browser errors.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", help="Directory for PNG files")
    parser.add_argument("--interactions", action="store_true", help="Check motion, pointer and focus instead")
    parser.add_argument("--theme", choices=("light", "dark"), help="One theme only; both by default")
    args = parser.parse_args()
    if args.interactions:
        with tempfile.TemporaryDirectory(prefix="kvasir-interactions-") as data_dir:
            seed_archive(str(Path(data_dir) / "kvasir.db"))
            with serve(data_dir) as url:
                check_interactions(url)
        return
    if not args.output:
        parser.error("output is required")
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(prefix="kvasir-screens-") as data_dir,
        tempfile.TemporaryDirectory(prefix="kvasir-cold-") as cold_dir,
    ):
        seed_archive(str(Path(data_dir) / "kvasir.db"))
        seed_archive(str(Path(cold_dir) / "kvasir.db"), cold=True)
        with serve(data_dir) as url, serve(cold_dir) as cold_url:
            capture(url, output, cold_url, (args.theme,) if args.theme else ("light", "dark"))


if __name__ == "__main__":
    main()
