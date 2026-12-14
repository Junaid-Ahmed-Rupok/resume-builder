"""Free mini-tools: match checker, keyword finder and BibTeX converter. No account needed.

Nothing pasted here is stored. Each tool has the same per-browser and per-IP limits
as the other anonymous endpoints, and the same length limits as the editor.
"""
from __future__ import annotations

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from apps.documents.limits import ensure_anon, limited
from apps.tailoring.engine import JDTooLongError, analyze_jd, score_match

MAX_RESUME_CHARS = 20_000
CATEGORY_NAMES = {"tool": "Tools and software", "skill": "Skills", "domain": "Field knowledge",
                  "qualification": "Qualifications", "soft": "Ways of working"}


def _resume_from_text(text: str) -> dict:
    """Pasted resume text -> the editor's format, one line per bullet, so uses count as evidence."""
    lines = [ln.strip(" •-*\t") for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return {"schema_version": 1, "doc_type": "industry", "basics": {"summary": ""},
            "experience": [{"role": "", "company": "", "bullets": lines}], "skills": []}


def _analyze(jd: str):
    try:
        analysis = analyze_jd(jd, max_chars=settings.MAX_JD_CHARS)
    except JDTooLongError as exc:
        return None, f"That job post is {exc.length:,} characters. Paste up to {exc.limit:,}."
    if not analysis.keywords:
        return None, "We didn't find skills or tools in that text. Is it the full job post?"
    return analysis, ""


def _respond(request, template, ctx, status=200):
    response = render(request, template, ctx, status=status)
    ensure_anon(request, response)
    return response


@require_http_methods(["GET", "POST"])
def match_checker(request):
    ctx = {"tool": "match", "resume": "", "jd": ""}
    if request.method == "POST":
        if limited(request, "tool-match", anon_rate=settings.RATELIMIT_TAILOR, user_rate=settings.RATELIMIT_TAILOR):
            return _respond(request, "core/tools/match.html", {**ctx, "error": "Too many checks in a minute. Wait a moment."}, 429)
        resume, jd = request.POST.get("resume", ""), request.POST.get("jd", "")
        ctx.update(resume=resume[:MAX_RESUME_CHARS], jd=jd[: settings.MAX_JD_CHARS])
        if len(resume) > MAX_RESUME_CHARS:
            ctx["error"] = f"Your resume text is {len(resume):,} characters. Paste up to {MAX_RESUME_CHARS:,}."
        elif not resume.strip() or not jd.strip():
            ctx["error"] = "Paste both your resume and the job post."
        else:
            analysis, error = _analyze(jd)
            if error:
                ctx["error"] = error
            else:
                match = score_match(analysis, _resume_from_text(resume))
                ctx["result"] = {
                    "score": match.score,
                    "matched": [r.keyword.label for r in match.results if r.status == "matched"],
                    "weak": [r.keyword.label for r in match.results if r.status == "weak"],
                    "missing": [r for r in match.results if r.status == "missing"],
                    "title": " · ".join(x for x in (analysis.title, analysis.company) if x),
                }
        if request.htmx:
            return _respond(request, "core/tools/_match_result.html", ctx, 400 if ctx.get("error") else 200)
    return _respond(request, "core/tools/match.html", ctx, 400 if ctx.get("error") else 200)


@require_http_methods(["GET", "POST"])
def keyword_finder(request):
    ctx = {"tool": "keywords", "jd": ""}
    if request.method == "POST":
        if limited(request, "tool-keywords", anon_rate=settings.RATELIMIT_TAILOR, user_rate=settings.RATELIMIT_TAILOR):
            return _respond(request, "core/tools/keywords.html", {**ctx, "error": "Too many checks in a minute. Wait a moment."}, 429)
        jd = request.POST.get("jd", "")
        ctx["jd"] = jd[: settings.MAX_JD_CHARS]
        if not jd.strip():
            ctx["error"] = "Paste a job post first."
        else:
            analysis, error = _analyze(jd)
            if error:
                ctx["error"] = error
            else:
                groups: dict[str, list] = {}
                for k in sorted(analysis.keywords, key=lambda k: -k.weight):
                    groups.setdefault(CATEGORY_NAMES.get(k.category, "Other"), []).append(k)
                ctx["groups"] = groups
                ctx["required"] = [k.label for k in analysis.keywords if k.importance == "required"]
                ctx["title"] = " · ".join(x for x in (analysis.title, analysis.company) if x)
        if request.htmx:
            return _respond(request, "core/tools/_keywords_result.html", ctx, 400 if ctx.get("error") else 200)
    return _respond(request, "core/tools/keywords.html", ctx, 400 if ctx.get("error") else 200)


def bibtex_converter(request):
    from .views import DEMO_BIBTEX

    return render(request, "core/tools/bibtex.html", {"tool": "bibtex", "demo_bibtex": DEMO_BIBTEX})


def tools_index(request):
    return render(request, "core/tools/index.html", {"tool": ""})
