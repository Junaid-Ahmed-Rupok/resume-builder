"""Tailor panel endpoint: analyse a job post against the posted document.

No database writes; the person decides what to accept in the browser.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from apps.documents.limits import ensure_anon, limited
from apps.documents.schema import SECTIONS, clean_document

from apps.documents.plans import can_tailor_program

from .academic import ProgramTooLongError, match_program
from .engine import JDTooLongError, analyze_jd, score_match, suggest_bullet_edits

_PATH = re.compile(r"^(\w+)\[(\d+)\]\.(\w+)\[(\d+)\]$")


def _where(doc: dict, path: str) -> str:
    """'experience[0].bullets[2]' -> 'Experience · Data Analyst · bullet 3'."""
    titles = {s["key"]: s["title"] for s in SECTIONS[doc["doc_type"]]}
    if path == "basics.summary":
        return "Summary"
    m = _PATH.match(path)
    if not m:
        return titles.get(path, path.capitalize())
    section, i, _, j = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
    try:
        item = doc[section][i]
    except (KeyError, IndexError):
        return titles.get(section, section)
    name = item.get("role") or item.get("name") or item.get("title") or ""
    return " · ".join(x for x in (titles.get(section, section), name, f"bullet {j + 1}") if x)


def _keyword(kw) -> dict:
    return {"term": kw.term, "label": kw.label, "importance": kw.importance, "category": kw.category}


@require_POST
def analyze(request):
    if limited(request, "tailor", anon_rate=settings.RATELIMIT_TAILOR, user_rate=settings.RATELIMIT_TAILOR):
        return JsonResponse({"error": "Too many checks in a minute. Wait a moment and try again."}, status=429)
    jd = request.POST.get("jd", "")
    if not jd.strip():
        return JsonResponse({"error": "Paste a job description first."}, status=400)
    raw = request.POST.get("doc", "")
    if len(raw.encode("utf-8")) > settings.MAX_DOC_BYTES:
        return JsonResponse({"error": "This document is too large to check."}, status=413)
    try:
        doc = clean_document(json.loads(raw or "{}"))
        analysis = analyze_jd(jd, max_chars=settings.MAX_JD_CHARS)
    except JDTooLongError as exc:
        return JsonResponse({"error": f"That job post is {exc.length:,} characters. Paste up to {exc.limit:,}: "
                                      "the duties and requirements are enough."}, status=400)
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"error": "We couldn't read your document. Reload the page and try again."}, status=400)
    if not analysis.keywords:
        return JsonResponse({"error": "We didn't find skills or tools in that text. Is it the full job post?"},
                            status=400)
    match = score_match(analysis, doc)
    suggestions = suggest_bullet_edits(match, doc)
    return JsonResponse({
        "title": analysis.title or "",
        "company": analysis.company or "",
        "score": match.score,
        "keywords": [{**_keyword(r.keyword), "status": r.status} for r in match.results],
        "suggestions": [
            {
                "id": f"{s.bullet_path}|{s.keyword.term}",
                "path": s.bullet_path,
                "where": _where(doc, s.bullet_path),
                "original": s.original,
                "suggested": s.suggested,
                "spans": [list(x) for x in s.highlight_spans],
                "note": s.note or "",
                "kind": s.kind,
                "keyword": _keyword(s.keyword),
            }
            for s in suggestions
        ],
    })


@require_POST
def program(request):
    """Tailor an academic CV to a program page or a professor's research description (Premium)."""
    if not can_tailor_program(request.user):
        return JsonResponse({"error": "Tailoring to a program or professor is part of Premium.", "premium": True},
                            status=403)
    if limited(request, "tailor", user_rate=settings.RATELIMIT_TAILOR):
        return JsonResponse({"error": "Too many checks in a minute. Wait a moment and try again."}, status=429)
    text = request.POST.get("text", "")
    if len(text.strip()) < 80:
        return JsonResponse({"error": "Paste the program page or the professor's research description "
                                      "(a paragraph or more)."}, status=400)
    raw = request.POST.get("doc", "")
    if len(raw.encode("utf-8")) > settings.MAX_DOC_BYTES:
        return JsonResponse({"error": "This document is too large to check."}, status=413)
    try:
        doc = clean_document(json.loads(raw or "{}"))
        result = match_program(text, doc)
    except ProgramTooLongError as exc:
        return JsonResponse({"error": f"That text is {exc.length:,} characters. Paste up to {exc.limit:,}."},
                            status=400)
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({"error": "We couldn't read your CV. Reload the page and try again."}, status=400)
    if not result.topics:
        return JsonResponse({"error": "We didn't find research topics in that text. Is it the research part "
                                      "of the page?"}, status=400)
    return JsonResponse({
        "score": result.score,
        "topics": [{"label": t.label, "status": t.status, "found_in": t.found_in} for t in result.topics],
        "advice": result.advice,
        "publications": result.top_publications,
    })


DEMO_JD = (Path(__file__).parent / "demo_jd.txt").read_text(encoding="utf-8")


def demo_context(jd: str) -> dict:
    """Run the real tailoring loop on the sample resume, for the landing page and the match checker."""
    from apps.exports.samples import INDUSTRY_SAMPLE

    doc = clean_document(INDUSTRY_SAMPLE)
    try:
        analysis = analyze_jd(jd, max_chars=settings.MAX_JD_CHARS)
    except JDTooLongError as exc:
        return {"error": f"That job post is {exc.length:,} characters. Paste up to {exc.limit:,}."}
    if not analysis.keywords:
        return {"error": "We didn't find skills or tools in that text. Is it the full job post?"}
    match = score_match(analysis, doc)
    suggestions = [s for s in suggest_bullet_edits(match, doc) if s.suggested][:2]
    # The real score after accepting the shown edit: apply it to a copy and score again.
    after = match.score
    if suggestions:
        import copy

        edited = copy.deepcopy(doc)
        if _apply(edited, suggestions[0].bullet_path, suggestions[0].suggested):
            after = score_match(analysis, edited).score
    return {
        "title": " · ".join(x for x in (analysis.title, analysis.company) if x),
        "score": match.score, "after": after,
        "matched": [r.keyword.label for r in match.results if r.status == "matched"][:6],
        "weak": [r.keyword.label for r in match.results if r.status == "weak"][:4],
        "missing": [r.keyword.label for r in match.results if r.status == "missing"][:5],
        "suggestions": [{"where": _where(doc, s.bullet_path), "original": s.original,
                         "pieces": _pieces(s.suggested, s.highlight_spans), "note": s.note} for s in suggestions],
    }


def _apply(doc: dict, path: str, text: str) -> bool:
    if path == "basics.summary":
        doc["basics"]["summary"] = text
        return True
    m = _PATH.match(path)
    if not m:
        return False
    try:
        doc[m.group(1)][int(m.group(2))][m.group(3)][int(m.group(4))] = text
    except (KeyError, IndexError, TypeError):
        return False
    return True


def _pieces(text: str, spans) -> list[tuple[str, bool]]:
    out, pos = [], 0
    for a, b in sorted(spans):
        if a > pos:
            out.append((text[pos:a], False))
        out.append((text[a:b], True))
        pos = b
    if pos < len(text):
        out.append((text[pos:], False))
    return out


@require_POST
def demo(request):
    if limited(request, "tailor-demo", anon_rate=settings.RATELIMIT_TAILOR, user_rate=settings.RATELIMIT_TAILOR):
        ctx = {"error": "Too many checks in a minute. Wait a moment and try again."}
        response = render(request, "tailoring/_demo.html", ctx, status=429)
        ensure_anon(request, response)
        return response
    jd = request.POST.get("jd", "")
    ctx = demo_context(jd) if jd.strip() else {"error": "Paste a job post first."}
    response = render(request, "tailoring/_demo.html", ctx, status=200 if "error" not in ctx else 400)
    ensure_anon(request, response)
    return response
