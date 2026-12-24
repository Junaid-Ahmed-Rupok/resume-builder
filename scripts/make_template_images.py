"""Draw the template pictures (gallery and editor thumbnails) from real PDFs.

    pip install pypdfium2 pillow
    python scripts/make_template_images.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.test_settings")
import django  # noqa: E402

django.setup()

import pypdfium2  # noqa: E402

from apps.exports.samples import ACADEMIC_SAMPLE, BD_SAMPLE, INDUSTRY_SAMPLE  # noqa: E402
from apps.exports.tasks import make_pdf  # noqa: E402

OUT = ROOT / "static" / "img" / "templates"
PAGES = [("modern", "en", INDUSTRY_SAMPLE, ""), ("classic", "en", INDUSTRY_SAMPLE, ""), ("minimal", "en", INDUSTRY_SAMPLE, ""),
         ("bold", "en", INDUSTRY_SAMPLE, ""), ("sidebar", "en", INDUSTRY_SAMPLE, ""), ("bd", "bn", BD_SAMPLE, ""),
         ("academic", "en-bn", ACADEMIC_SAMPLE, "")]
for key, lang, doc, accent in PAGES:
    pdf = pypdfium2.PdfDocument(make_pdf(key, {**doc, "accent": accent}, "A4", show_footer=False))
    page = pdf[0].render(scale=909 / pdf[0].get_width()).to_pil().convert("RGB")
    page.resize((909, 1286)).save(OUT / f"{key}-{lang}-A4.webp", quality=82)
    page.resize((120, 170)).save(OUT / f"{key}-thumb.webp", quality=80)
    print(key)
