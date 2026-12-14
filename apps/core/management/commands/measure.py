"""Step 12 measurements, run on the real server:
    docker compose -f deploy/docker-compose.prod.yml exec web python manage.py measure
Times the live preview, the tailoring analysis, a database round trip (Neon may be
waking up the first time) and PDF generation, including the 4+ page academic CV,
with peak memory for each PDF.
"""
import statistics
import time
import tracemalloc

from django.core.management.base import BaseCommand
from django.db import connection

from apps.documents.schema import clean_document
from apps.exports.pdf import render_document_html
from apps.exports.samples import ACADEMIC_SAMPLE, INDUSTRY_SAMPLE
from apps.exports.tasks import make_pdf
from apps.tailoring.engine import analyze_jd, score_match, suggest_bullet_edits

JD = ("Data Analyst. Required: SQL, Python, Power BI and stakeholder communication. You will build dashboards, "
      "clean data and present findings. Nice to have: Tableau, A/B testing.")


def _ms(fn, n=5):
    times = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t) * 1000)
    return statistics.median(times), max(times)


class Command(BaseCommand):
    help = "Measure preview, tailoring, database and PDF timings on this machine."

    def handle(self, *args, **opts):
        ind, aca = clean_document(INDUSTRY_SAMPLE), clean_document(ACADEMIC_SAMPLE)
        rows = []

        def db():
            with connection.cursor() as c:
                c.execute("SELECT 1")
        t = time.perf_counter()
        db()
        rows.append(("Database, first query (Neon may wake up)", (time.perf_counter() - t) * 1000, None))
        rows.append(("Database, warm query", *_ms(db)))
        rows.append(("Live preview render (industry)", *_ms(lambda: render_document_html("modern", ind))))
        rows.append(("Live preview render (academic)", *_ms(lambda: render_document_html("academic", aca))))

        def tailor():
            match = score_match(analyze_jd(JD), ind)
            suggest_bullet_edits(match, ind)
        rows.append(("Tailoring analysis", *_ms(tailor)))
        for label, key, d in (("PDF, 1-page resume", "modern", ind), ("PDF, 4+ page academic CV", "academic", aca)):
            tracemalloc.start()
            t = time.perf_counter()
            pdf = make_pdf(key, d)
            took = (time.perf_counter() - t) * 1000
            peak = tracemalloc.get_traced_memory()[1] / 1e6
            tracemalloc.stop()
            rows.append((f"{label} ({len(pdf) // 1024} KB, peak {peak:.0f} MB Python memory)", took, None))
        for name, median, worst in rows:
            extra = f"   worst {worst:.0f} ms" if worst is not None else ""
            self.stdout.write(f"{name:<70} {median:>7.0f} ms{extra}")
        self.stdout.write("\nAlso run from your laptop:  curl -o NUL -s -w \"%{time_total}\\n\" https://your-domain/")
