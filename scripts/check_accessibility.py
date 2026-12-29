"""Open every main page in Chrome, on a desktop and a phone, and fail on what a machine can catch: WCAG 2.2 A and AA
problems (axe-core), script errors, sideways scrolling and pages heavier than their budget.

    pip install playwright && npm install --prefix /tmp/axe axe-core@4
    python manage.py runserver &
    python scripts/check_accessibility.py --axe /tmp/axe/node_modules/axe-core/axe.min.js

Machines find about half of accessibility problems by volume, so this doesn't replace trying the site with a
keyboard and a screen reader (docs/ux-research.md).
"""
import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = ["/", "/pricing/", "/editor/", "/editor/?type=academic", "/templates/", "/why-us/", "/examples/",
         "/tools/resume-match-checker/", "/accounts/signup/", "/accounts/login/", "/privacy/", "/terms/"]
BUDGET_KB = {"/": 750, "/editor/": 750}  # a first visit, uncompressed; the fonts alone used to be 880 KB
RULES = ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--axe", required=True)
    args.add_argument("--base", default="http://localhost:8000")
    args = args.parse_args()
    axe, bad = Path(args.axe).read_text(encoding="utf-8"), []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        for width in (1440, 390):
            for url in PAGES:
                ctx = browser.new_context(viewport={"width": width, "height": 850}, reduced_motion="reduce", bypass_csp=True)
                page, where, size = ctx.new_page(), f"{url} at {width}px", [0]
                page.on("pageerror", lambda e, where=where: bad.append(f"{where}: script error: {e}"))
                page.on("response", lambda r, size=size: size.__setitem__(0, size[0] + int(r.headers.get("content-length") or 0)))
                answer = page.goto(args.base + url)
                page.wait_for_timeout(900)
                if answer.status != 200:
                    bad.append(f"{where}: answered {answer.status}")
                    continue
                if size[0] / 1024 > BUDGET_KB.get(url, 10_000):
                    bad.append(f"{where}: {size[0] // 1024} KB, over the {BUDGET_KB[url]} KB budget")
                page.evaluate(axe)
                views = [None]
                if width < 1024 and url.startswith("/editor/"):
                    views = ["Edit", "Preview", "Tailor" if "academic" in url else "Improve"]
                for view in views:
                    if view:
                        page.click(f'role=tab[name="{view}"]')
                        page.wait_for_timeout(300)
                    found = page.evaluate("tags => axe.run({runOnly: tags}).then(r => r.violations.map(v => [v.id, v.nodes[0].html.slice(0, 140)]))", RULES)
                    bad += [f"{where} {view or ''}: {rule}: {html}" for rule, html in found]
                if page.evaluate("document.documentElement.scrollWidth") > width:
                    bad.append(f"{where}: scrolls sideways")
                ctx.close()
        browser.close()
    print("\n".join(bad) or f"{len(PAGES)} pages, two sizes: nothing found")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
