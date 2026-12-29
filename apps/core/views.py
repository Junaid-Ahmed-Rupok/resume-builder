import json

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render

from .content import COMPARE_CHECKED, FAQ, LOOM_JOBS, LOOM_ROWS, TEMPLATES

DEMO_BIBTEX = """@article{jahan2026amortized,
  author  = {Jahan, Nusrat and Chowdhury, Tanvir},
  title   = {Amortized invariant learning for fair clinical risk prediction},
  journal = {Journal of Machine Learning Research},
  volume  = {10},
  pages   = {100--112},
  year    = {2026},
  doi     = {10.1234/example.2026.000}
}
@inproceedings{rahman2025calibrated,
  author    = {Rahman, Karim and Jahan, Nusrat},
  title     = {Calibrated uncertainty under distribution shift},
  booktitle = {Proceedings of the Conference on Health, Inference, and Learning},
  pages     = {55--67},
  year      = {2025}
}"""


def _loom_rows():
    """The first job's rows, drawn by the server so the hero is complete before any script runs."""
    from django.utils.html import escape
    from django.utils.safestring import mark_safe

    rows = LOOM_JOBS[0]["rows"]

    def marked(text):
        parts = escape(text).split("*")
        return mark_safe("".join(f"<mark>{p}</mark>" if i % 2 else p for i, p in enumerate(parts)))  # noqa: S308 - our own copy, escaped

    return [{"key": key, "cls": cls, "html": marked(rows[key])} for key, cls in LOOM_ROWS]


def home(request):
    from .pricing import PRICES, detect_region
    from apps.scholar.bibtex import parse_bibtex
    from apps.scholar.cite import format_reference, to_html
    from apps.tailoring.views import DEMO_JD, demo_context

    from django.core.cache import cache

    def build():
        refs = [to_html(format_reference(p, "apa", "Jahan, N.")) for p in parse_bibtex(DEMO_BIBTEX).publications]
        return {"demo": demo_context(DEMO_JD), "demo_refs": refs}

    demos = cache.get_or_set("landing:demos:v1", build, 3600)  # same sample every time, so work it out once
    return render(request, "core/landing.html", {
        "demo_jd": DEMO_JD, "demo_bibtex": DEMO_BIBTEX, **demos,
        "loom_rows": _loom_rows(), "loom_jobs": LOOM_JOBS, "loom_json": json.dumps(LOOM_JOBS, ensure_ascii=False),
        "loom_price": PRICES[detect_region(request)], "compare_checked": COMPARE_CHECKED,
        "templates": TEMPLATES, "faq": [(q, a.format(site=settings.SITE_NAME)) for q, a in FAQ],
    })


def healthz(request):
    """Cheap health check for uptime monitors. Touches the database once."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception:  # noqa: BLE001 - report, don't crash
        db_ok = False
    return JsonResponse({"ok": db_ok}, status=200 if db_ok else 503)


# ---------------------------------------------------------------------------
# Signed-in pages: dashboard and account deletion
# ---------------------------------------------------------------------------
from django.contrib import messages  # noqa: E402
from django.contrib.auth import logout  # noqa: E402
from django.contrib.auth.decorators import login_required  # noqa: E402
from django.shortcuts import redirect  # noqa: E402
from django.views.decorators.http import require_http_methods  # noqa: E402


@login_required
def dashboard(request):
    from apps.documents.models import Document
    from apps.documents.plans import can_add_document, is_premium
    from apps.jobs.models import CoverLetter, Job

    bases = (Document.objects.filter(owner=request.user, parent=None).order_by("-updated")
             .prefetch_related("versions"))
    ctx = {
        "documents": bases,
        "premium": is_premium(request.user),
        "can_add": can_add_document(request.user),
        "job_count": Job.objects.filter(owner=request.user).count(),
        "letter_count": CoverLetter.objects.filter(owner=request.user).count(),
    }
    return render(request, "core/dashboard.html", ctx)


@login_required
@require_http_methods(["GET", "POST"])
def delete_account(request):
    """Delete the account and everything in it, after the person types their email to confirm."""
    from .accounts import delete_user_data

    error = ""
    if request.method == "POST":
        typed = (request.POST.get("confirm") or "").strip().lower()
        if typed and typed == (request.user.email or "").lower():
            user = request.user
            logout(request)
            delete_user_data(user)
            messages.success(request, "Your account and everything in it are deleted.")
            return redirect("home")
        error = "That doesn't match your email address, so nothing was deleted."
    return render(request, "core/delete_account.html", {"error": error})


# ---------------------------------------------------------------------------
# Pricing and the template gallery
# ---------------------------------------------------------------------------

def pricing(request):
    from apps.documents.plans import is_premium

    from .pricing import FREE_FEATURES, PLANS, PREMIUM_FEATURES, PRICES, detect_region

    site = settings.SITE_NAME
    region = detect_region(request)
    return render(request, "core/pricing.html", {
        "active": "pricing",
        "region": region,
        "prices": PRICES,
        "free": [f.format(site=site) for f in FREE_FEATURES],
        "premium_features": PREMIUM_FEATURES,
        "is_premium": is_premium(request.user),
        "plans": {k: {**p, "prices": [{"region": r, "price": x.amount(k)} for r, x in PRICES.items()]}
                  for k, p in PLANS.items()},
        "regions": [{"region": r, "on_sale": p.available} for r, p in PRICES.items()],
    })


def template_gallery(request):
    from apps.documents.plans import FREE_TEMPLATES

    from .content import TEMPLATES

    filters = [("all", "All"), ("job", "Job resume"), ("academic", "Academic"), ("bd", "Bangladesh")]
    items = [{**t, "free": t["key"] in FREE_TEMPLATES} for t in TEMPLATES]
    return render(request, "core/templates.html", {"active": "templates", "templates": items, "filters": filters})


# ---------------------------------------------------------------------------
# Trust pages
# ---------------------------------------------------------------------------

def _legal_ctx(active):
    return {"active": active, "contact": settings.CONTACT_EMAIL, "legal_name": settings.LEGAL_NAME,
            "updated": settings.LEGAL_UPDATED, "keep_minutes": settings.EXPORT_KEEP_MINUTES, "hosting_name": settings.HOSTING_NAME}


def why(request):
    from .content import COMPARE, COMPARE_CHECKED, COMPARE_SOURCES

    return render(request, "core/why.html", {"active": "why", "compare": COMPARE, "checked": COMPARE_CHECKED,
                                             "sources": COMPARE_SOURCES})


def privacy(request):
    return render(request, "core/privacy.html", _legal_ctx("privacy"))


def terms(request):
    return render(request, "core/terms.html", _legal_ctx("terms"))


# ---------------------------------------------------------------------------
# Example pages and free mini-tools (Step 11)
# ---------------------------------------------------------------------------
from django.http import Http404  # noqa: E402


def examples(request):
    from .examples import EXAMPLES

    return render(request, "core/examples.html", {"examples": EXAMPLES})


def example(request, slug):
    from apps.documents.schema import clean_document
    from apps.exports.pdf import render_document_html

    from .examples import BY_SLUG, EXAMPLES

    ex = BY_SLUG.get(slug)
    if ex is None:
        raise Http404
    doc = clean_document(ex["doc"])
    others = [e for e in EXAMPLES if e["slug"] != slug][:4]
    return render(request, "core/example.html", {
        "ex": ex, "doc_type": doc["doc_type"], "others": others,
        "doc_html": render_document_html(ex["template"], doc, show_footer=False, web=True),
    })


def robots_txt(request):
    from django.http import HttpResponse

    lines = ["User-agent: *", "Disallow: /editor/", "Disallow: /export/", "Disallow: /accounts/",
             "Disallow: /dashboard/", "Disallow: /jobs/", "Disallow: /cover-letters/", "Disallow: /admin/",
             "Disallow: /i18n/", "Allow: /", "", f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")
