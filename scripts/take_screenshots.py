"""Take screenshots of the running site for the README.

Run the site first (docker compose up), then on your laptop:
    pip install playwright
    python -m playwright install chromium
    python scripts/take_screenshots.py            # or: --base http://localhost:8000

Pictures go to docs/screenshots/site-*.png. Only public pages are captured,
so no account or personal data appears in them.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = [
    ("home", "/"),
    ("editor", "/editor/"),
    ("pricing", "/pricing/"),
    ("why-us", "/why-us/"),
    ("examples", "/examples/"),
    ("tools", "/tools/"),
]
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        for name, path in PAGES:
            page.goto(args.base.rstrip("/") + path, wait_until="networkidle")
            page.wait_for_timeout(4500)  # let the threads finish weaving
            target = OUT / f"site-{name}.png"
            page.screenshot(path=str(target))
            print("saved", target)
        browser.close()


if __name__ == "__main__":
    main()
