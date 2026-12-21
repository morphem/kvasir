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
        box = page.locator("#verdicts .card .pick-name").first.bounding_box()
        if box is None or box["y"] < 0 or box["y"] + box["height"] > height:
            report(f"The first {lens} pick is outside {suffix}: {box}.")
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


def capture(url: str, output: Path, cold_url: str | None = None) -> None:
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
            for (width, height), theme in product(VIEWPORTS, ("light", "dark")):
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
                    page.on(
                        "requestfailed",
                        lambda request: report(
                            f"Request failed. {request.url} ({request.failure})"
                        ),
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
    parser.add_argument("output", type=Path, help="Directory for PNG files")
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(prefix="kvasir-screens-") as data_dir,
        tempfile.TemporaryDirectory(prefix="kvasir-cold-") as cold_dir,
    ):
        seed_archive(str(Path(data_dir) / "kvasir.db"))
        seed_archive(str(Path(cold_dir) / "kvasir.db"), cold=True)
        with serve(data_dir) as url, serve(cold_dir) as cold_url:
            capture(url, output, cold_url)


if __name__ == "__main__":
    main()
