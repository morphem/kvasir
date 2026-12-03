"""Capture every Kvasir tab with a local archive of saved readings."""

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
from kvasir.collectors import aa_agents, artificialanalysis, copilot, livenerf, stupidlevel

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
VIEWPORTS = ((1920, 1080), (390, 844))


def seed_archive(db_path: str) -> None:
    db.init(db_path)
    records, version = artificialanalysis.parse_release(
        (FIXTURES / "artificialanalysis-model-page.html").read_text(encoding="utf-8")
    )
    rows, _ = artificialanalysis.fold(list(records.values()))
    readings = [
        (artificialanalysis.SOURCE, rows, {"benchmark_version": version, "row_count": len(rows)})
    ]
    for collector, filename in (
        (copilot, "copilot-models-and-pricing.html"),
        (stupidlevel, "stupidlevel-scores.json"),
        (aa_agents, "artificialanalysis-coding-agents.html"),
        (livenerf, "livenerf-readme.md"),
    ):
        rows, meta = collector.parse((FIXTURES / filename).read_text(encoding="utf-8"))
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


def capture(url: str, output: Path) -> None:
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
                    page.goto(url)
                    capture_tabs(page, output, f"{theme}-{width}x{height}")
                finally:
                    page.close()
        finally:
            browser.close()

    if errors:
        raise SystemExit(f"The screen check found {len(errors)} browser errors.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory for PNG files")
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kvasir-screens-") as data_dir:
        seed_archive(str(Path(data_dir) / "kvasir.db"))
        with serve(data_dir) as url:
            capture(url, output)


if __name__ == "__main__":
    main()
