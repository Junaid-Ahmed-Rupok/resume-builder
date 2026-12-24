"""Template acceptance test (Step 3 approval gate).

For every document template, at A4 and US Letter, with English and Bangla text:
  1. renders the PDF through the real WeasyPrint path (apps/exports/pdf.py);
  2. checks no text sticks out past the page's content area (clipping);
  3. checks no section heading is left alone at the bottom of a page;
  4. checks every font in the PDF is embedded, and Bangla fonts are present;
  5. checks the academic CV sample runs to at least 4 pages;
  6. writes the PDFs and a PNG of each page to acceptance/out/ for a visual check.

Run inside the project (Docker or venv):
    python acceptance/run_acceptance.py
Exit code 0 = all templates pass.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_SECRET_KEY", "acceptance-test-only")

import logging  # noqa: E402

import django  # noqa: E402

logging.getLogger("fontTools").setLevel(logging.ERROR)
logging.getLogger("weasyprint.progress").setLevel(logging.ERROR)

django.setup()

from pypdf import PdfReader  # noqa: E402

from apps.exports.pdf import html_to_document, render_document_html  # noqa: E402
from apps.exports.samples import ACADEMIC_SAMPLE, BD_SAMPLE, INDUSTRY_SAMPLE  # noqa: E402

OUT = ROOT / "acceptance" / "out"
OUT.mkdir(parents=True, exist_ok=True)

CASES = [
    ("modern", "en", INDUSTRY_SAMPLE),
    ("modern", "bn", BD_SAMPLE),
    ("classic", "en", INDUSTRY_SAMPLE),
    ("classic", "bn", BD_SAMPLE),
    ("minimal", "en", INDUSTRY_SAMPLE),
    ("minimal", "bn", BD_SAMPLE),
    ("bd", "bn", BD_SAMPLE),
    ("bold", "en", INDUSTRY_SAMPLE),
    ("bold", "bn", BD_SAMPLE),
    ("sidebar", "en", INDUSTRY_SAMPLE),
    ("sidebar", "bn", BD_SAMPLE),
    ("academic", "en+bn", ACADEMIC_SAMPLE),
]
SIZES = ["A4", "Letter"]
TOL = 0.75  # CSS px of tolerance for rounding


def _walk(box):
    yield box
    for child in getattr(box, "children", []) or []:
        yield from _walk(child)


def _classes(box):
    el = getattr(box, "element", None)
    return (el.get("class") or "").split() if el is not None else []


stats = {"headings": 0, "texts": 0}


def check_layout(document):
    clipped, orphans = [], []
    headings_all, n_text = [], 0
    for pno, page in enumerate(document.pages, start=1):
        pb = page._page_box
        left = pb.margin_left + pb.border_left_width + pb.padding_left
        right = page.width - (pb.margin_right + pb.border_right_width + pb.padding_right)
        content_boxes, lines, headings = [], [], []
        for child in pb.children:
            if type(child).__name__ == "MarginBox":
                continue
            content_boxes.append(child)
        for root in content_boxes:
            for box in _walk(root):
                name = type(box).__name__
                if name == "TextBox":
                    n_text += 1
                    x2 = box.position_x + box.width
                    if box.position_x < left - TOL or x2 > right + TOL:
                        clipped.append(f"page {pno}: '{box.text[:40]}' runs to x={x2:.1f} (limit {right:.1f})")
                if name == "LineBox":
                    lines.append(box)
                cls = _classes(box)
                if ("sec-title" in cls or "sub-title" in cls) and name in ("BlockBox",):
                    headings.append(box)
        headings_all.extend(headings)
        for h in headings:
            h_bottom = h.position_y + h.margin_height()
            below = [ln for ln in lines if ln.position_y >= h_bottom - TOL]
            if not below:
                text = "".join(b.text for b in _walk(h) if type(b).__name__ == "TextBox")
                orphans.append(f"page {pno}: heading '{text}' has nothing under it")
    stats["headings"] += len(headings_all)
    stats["texts"] += n_text
    return clipped, orphans


def check_fonts(pdf_path: Path, expect_bangla: bool):
    reader = PdfReader(str(pdf_path))
    names, not_embedded = set(), []
    for page in reader.pages:
        fonts = (page.get("/Resources") or {}).get("/Font") or {}
        for ref in fonts.values():
            font = ref.get_object()
            base = str(font.get("/BaseFont", ""))
            names.add(base.split("+")[-1])
            desc = font.get("/FontDescriptor")
            if desc is None and "/DescendantFonts" in font:
                desc = font["/DescendantFonts"][0].get_object().get("/FontDescriptor")
            desc = desc.get_object() if desc is not None else {}
            if not any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                not_embedded.append(base)
    has_bangla = any("Bengali" in n or "Bangla" in n for n in names)
    problems = [f"font not embedded: {n}" for n in not_embedded]
    if expect_bangla and not has_bangla:
        problems.append("Bangla text present but no Bengali font in the PDF")
    return sorted(names), problems, len(reader.pages)


def main() -> int:
    report, failed = [], 0
    for key, lang, doc in CASES:
        html = render_document_html(key, doc, show_footer=True)
        for size in SIZES:
            name = f"{key}-{lang}-{size}"
            document = html_to_document(html, page_size=size)
            pdf_path = OUT / f"{name}.pdf"
            document.write_pdf(pdf_path)
            clipped, orphans = check_layout(document)
            fonts, font_problems, pages = check_fonts(pdf_path, expect_bangla="bn" in lang)
            problems = clipped + orphans + font_problems
            if key == "academic" and pages < 4:
                problems.append(f"academic sample is only {pages} pages (needs 4 or more)")
            w_mm = document.pages[0].width * 25.4 / 96
            h_mm = document.pages[0].height * 25.4 / 96
            subprocess.run(["pdftoppm", "-png", "-r", "70", str(pdf_path), str(OUT / name)], check=False)
            ok = not problems
            failed += not ok
            report.append({"case": name, "pages": pages, "page_mm": f"{w_mm:.0f}x{h_mm:.0f}", "fonts": fonts,
                           "pass": ok, "problems": problems})
            print(f"{'PASS' if ok else 'FAIL'}  {name:24s} pages={pages} size={w_mm:.0f}x{h_mm:.0f}mm fonts={len(fonts)}")
            for p in problems:
                print("      -", p)
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Checked {stats['texts']} text runs and {stats['headings']} headings.")
    print(f"\n{len(report) - failed}/{len(report)} cases pass. Output in {OUT}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
