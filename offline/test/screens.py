"""Opens the offline builder in real Chromium (phone and computer sizes), goes through the main
steps, and saves screenshots and a PDF of the sample in the folder given as the first argument.
Fails if the page logs any error (a broken script, or anything the page's security rules block).

Used by the GitHub build:  python offline/test/screens.py shots/
"""
import functools
import http.server
import pathlib
import sys
import threading

from playwright.sync_api import sync_playwright

BUILDER = pathlib.Path(__file__).resolve().parent.parent / "builder"
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "shots")
OUT.mkdir(parents=True, exist_ok=True)

handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(BUILDER))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/index.html"

errors = []


def watch(page):
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))


with sync_playwright() as p:
    browser = p.chromium.launch()

    phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="en-US")
    watch(phone)
    phone.goto(URL)
    phone.screenshot(path=OUT / "phone-1-home.png")
    phone.get_by_role("button", name="Try the sample", exact=True).click()
    phone.screenshot(path=OUT / "phone-2-editor.png")
    phone.get_by_role("tab", name="Design").click()
    phone.screenshot(path=OUT / "phone-3-design.png")
    phone.get_by_role("tab", name="Preview").click()
    phone.wait_for_timeout(500)
    phone.screenshot(path=OUT / "phone-4-preview.png")
    phone.get_by_role("button", name="Back", exact=True).click()
    phone.get_by_role("button", name="বাংলা", exact=True).click()
    phone.get_by_role("button", name="বাংলাদেশি নমুনা (বাংলা)").click()
    phone.get_by_role("tab", name="প্রিভিউ").click()
    phone.wait_for_timeout(500)
    phone.screenshot(path=OUT / "phone-5-bangla-preview.png")

    # Tailor to a job: paste a post and get the tailored copy.
    post = (BUILDER.parent.parent / "apps" / "tailoring" / "demo_jd.txt").read_text(encoding="utf-8")
    tail = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="en-US")
    watch(tail)
    tail.goto(URL)
    me = (BUILDER.parent / "test" / "importer_inputs" / "notes.txt").read_text(encoding="utf-8")
    tail.get_by_role("button", name="Tailor to a job", exact=True).click()
    tail.fill("#person-text", me)
    tail.fill("#jd-text", post)
    tail.screenshot(path=OUT / "phone-6-tailor-boxes.png", full_page=True)
    tail.get_by_role("button", name="Make my tailored CV").click()
    tail.wait_for_timeout(300)
    tail.screenshot(path=OUT / "phone-7-tailored.png", full_page=True)

    desk = browser.new_page(viewport={"width": 1366, "height": 800}, locale="en-US")
    watch(desk)
    desk.goto(URL)
    desk.get_by_role("button", name="Try the sample", exact=True).click()
    desk.wait_for_timeout(500)
    desk.screenshot(path=OUT / "desktop-1-editor.png")
    # What "Save PDF" prints: the same page in print mode.
    desk.evaluate("document.getElementById('print-root').innerHTML = document.getElementById('paper').innerHTML")
    desk.pdf(path=OUT / "sample-modern.pdf", format="A4", prefer_css_page_size=True, print_background=True)

    browser.close()

server.shutdown()
if errors:
    print("Errors on the page:\n" + "\n".join(errors))
    sys.exit(1)
print("No errors. Files in", OUT)
