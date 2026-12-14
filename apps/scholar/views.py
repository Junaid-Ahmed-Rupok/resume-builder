"""Publication import (Premium) and the free formatter demo used on the landing page and mini-tool."""
from __future__ import annotations

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from apps.documents.limits import ensure_anon, limited
from apps.documents.plans import can_import_publications

from .bibtex import MAX_BIBTEX_BYTES, parse_bibtex
from .cite import STYLES, format_reference, to_html
from .orcid import OrcidError, fetch_publications

DEMO_MAX = 25


def _bibtex_text(request) -> str:
    upload = request.FILES.get("file")
    if upload:
        if upload.size > MAX_BIBTEX_BYTES:
            return "x" * (MAX_BIBTEX_BYTES + 1)  # parse_bibtex turns this into the size warning
        return upload.read().decode("utf-8", errors="replace")
    return request.POST.get("bibtex", "")


@require_POST
def demo(request):
    """Paste BibTeX, see a formatted list. Free and anonymous; no import."""
    if limited(request, "bibtex-demo"):
        response = render(request, "scholar/_demo.html", {"error": "Please wait a moment and try again."},
                          status=429)
        ensure_anon(request, response)
        return response
    style = request.POST.get("style") if request.POST.get("style") in dict(STYLES) else "apa"
    me = request.POST.get("me", "")[:120]
    result = parse_bibtex(_bibtex_text(request))
    pubs = result.publications[:DEMO_MAX]
    refs = [to_html(format_reference(p, style, me)) for p in pubs]
    more = len(result.publications) - len(pubs)
    response = render(request, "scholar/_demo.html",
                      {"refs": refs, "warnings": result.warnings[:5], "style": style, "more": more})
    ensure_anon(request, response)
    return response


def _premium_json(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Create a free account and upgrade to Premium to import publications.",
                             "premium": True}, status=403)
    if not can_import_publications(request.user):
        return JsonResponse({"error": "Importing publications is part of Premium. You can still type them in.",
                             "premium": True}, status=403)
    return None


@require_POST
def import_bibtex(request):
    if (denied := _premium_json(request)) is not None:
        return denied
    if limited(request, "import", user_rate=settings.RATELIMIT_IMPORT):
        return JsonResponse({"error": "That's a lot of imports. Please wait a minute."}, status=429)
    result = parse_bibtex(_bibtex_text(request))
    return JsonResponse({"publications": result.publications, "warnings": result.warnings})


@require_POST
def import_orcid(request):
    if (denied := _premium_json(request)) is not None:
        return denied
    if limited(request, "import", user_rate=settings.RATELIMIT_IMPORT):
        return JsonResponse({"error": "That's a lot of imports. Please wait a minute."}, status=429)
    try:
        pubs = fetch_publications(request.POST.get("orcid", ""))
    except OrcidError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    warnings = [] if pubs else ["Your ORCID record has no public works yet."]
    return JsonResponse({"publications": pubs, "warnings": warnings})
