"""Render the Step 3 design mockups to static HTML for review.

    python manage.py render_mockups            -> mockups/dist/
Build the CSS first (tools\\tailwindcss.exe -i static/src/input.css -o static/css/app.css).
The pages are ordinary Django templates in templates/mockups/; Steps 4 to 8 turn them
into real views. Sample data below is made up.
"""
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.template.loader import render_to_string
from django.test.utils import override_settings

from apps.core.content import FAQ, TEMPLATES  # noqa: E402  (shared with the real pages)

COLUMNS = [
    {"name": "Saved", "jobs": [{"role": "BI Analyst", "org": "Meghna Foods", "version": "Base resume", "date": "Saved 12 Dec"}]},
    {"name": "Applied", "jobs": [
        {"role": "Senior Data Analyst", "org": "Northwind Retail", "version": "Northwind, Senior Data Analyst", "date": "Applied 10 Dec", "next": "Follow up 17 Dec"},
        {"role": "Data Analyst", "org": "Padma Bank", "version": "Padma, Data Analyst", "date": "Applied 8 Dec"}]},
    {"name": "Interview", "jobs": [{"role": "BI Lead", "org": "Brightpath Logistics", "version": "Brightpath, BI Lead", "date": "Interview 16 Dec, 11:00", "next": "Prepare case study"}]},
    {"name": "Offer", "jobs": []},
    {"name": "Closed", "jobs": [{"role": "Analytics Intern", "org": "Karnaphuli Tech", "version": "Base resume", "date": "Closed 1 Dec"}]},
]
from apps.core.pricing import FREE_FEATURES, PREMIUM_FEATURES  # noqa: E402

FREE = [f.format(site="Seamline") for f in FREE_FEATURES]
PREMIUM = PREMIUM_FEATURES
from apps.core.content import COMPARE  # noqa: E402,F811
PAGES = [
    ("landing.html", "Landing page", "sparkles", "Both toggle states: Job resume with the tailoring demo, Academic CV with the BibTeX demo."),
    ("editor.html", "Editor with Tailor panel", "target", "Desktop: form, live preview and the Tailor panel with accept, edit and reject."),
    ("editor-mobile.html", "Editor on a phone", "smartphone", "Edit, Preview and Tailor tabs at 390 px wide."),
    ("academic-editor.html", "Academic CV editor", "graduation-cap", "BibTeX, ORCID and Google Scholar import, name highlighting, tailor to a program."),
    ("tracker.html", "Job tracker", "kanban", "Five columns, each job linked to the version you sent."),
    ("templates.html", "Template gallery", "layout-template", "Real PDF previews with filters."),
    ("pricing.html", "Pricing", "hand-coins", "Region selector, monthly or yearly, Bangladesh marked coming soon."),
    ("why.html", "Why us", "scale", "Honest comparison with common practice."),
]
SWATCHES = [("Primary 600", "#4F46E5", "buttons, links"), ("Primary 700", "#4338CA", "headings, text"), ("Accent 700", "#0F766E", "academic side"),
            ("Ink 900", "#0F172A", "body text"), ("Added", "#DCFCE7", "+ underline"), ("Removed", "#FEE2E2", "+ strikethrough"),
            ("Suggested", "#FEF08A", "+ dotted underline"), ("Weak", "#FEF3C7", "+ alert icon")]


class Command(BaseCommand):
    help = "Render the design mockups to mockups/dist/ as static HTML."

    def handle(self, *args, **opts):
        base = Path(settings.BASE_DIR)
        out = base / "mockups" / "dist"
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        ctx = {"templates": TEMPLATES, "faq": [(q, a.format(site="Seamline")) for q, a in FAQ], "columns": COLUMNS, "free": FREE, "premium": PREMIUM,
               "compare": COMPARE, "pages": PAGES, "swatches": SWATCHES, "tabs": ["edit", "preview", "tailor"],
               "filters": [("all", "All"), ("ats", "Hiring-software friendly"), ("bd", "Bangladesh"), ("academic", "Academic")],
               "SITE_NAME": "Seamline", "LANGUAGE_CODE": "en"}
        active = {"templates.html": "templates", "academic-editor.html": "academic", "tracker.html": "tracker",
                  "pricing.html": "pricing", "why.html": "why"}
        with override_settings(STATIC_URL="static/", STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}):
            for page in ["index.html"] + [p[0] for p in PAGES]:
                html = render_to_string(f"mockups/{page}", {**ctx, "active": active.get(page)})
                # relative paths, so the pages open from a folder or any host
                html = html.replace('="/static/', '="static/')
                (out / page).write_text(html, encoding="utf-8")
        for sub in ["css/app.css", "fonts/web", "img/templates", "vendor"]:
            src, dst = base / "static" / sub, out / "static" / sub
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst) if src.is_dir() else shutil.copy2(src, dst)
        self.stdout.write(self.style.SUCCESS(f"Mockups written to {out}"))
