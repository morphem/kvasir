"""Render web/og.jpg, the link preview card. Edit tools/og.html, never the picture.

    uv run --no-project --with playwright python tools/og.py
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

with sync_playwright() as play:
    browser = play.chromium.launch()
    page = browser.new_page(viewport={"width": 1200, "height": 630}, color_scheme="dark")
    page.goto((ROOT / "tools" / "og.html").as_uri())
    page.screenshot(path=ROOT / "web" / "og.jpg", type="jpeg", quality=88)
    browser.close()
