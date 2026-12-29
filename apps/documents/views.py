"""Editor, live preview, PDF export and saving.

The preview endpoint is deliberately cheap: it renders only the document
partial, never writes to the database and never calls WeasyPrint. PDFs are
made in the background (huey) and polled for.
"""
from __future__ import annotations

import copy
from urllib.parse import urlencode
import json

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_POST

from apps.exports.models import ExportJob
from apps.exports.pdf import render_document_html
from apps.exports.samples import ACADEMIC_SAMPLE, INDUSTRY_SAMPLE
from apps.exports.tasks import clear_old_exports, run_export

from .limits import anon_key, ensure_anon, limited, new_anon_key
from .models import Document
from .plans import (can_add_document, can_add_version, can_import_publications, can_tailor_program, can_use_template,
                    is_premium, locked_templates)
from .schema import DOC_TYPES, SCHEMA_VERSION, TEMPLATES_BY_TYPE, blank_document, clean_document, editor_schema

SAMPLES = {"industry": INDUSTRY_SAMPLE, "academic": ACADEMIC_SAMPLE}
PAGE_SIZES = ("A4", "Letter")


class BadDocument(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def show_footer_for(user) -> bool:
    """Free plan: one small "Made with" line. Premium (Step 8) removes it."""
    from apps.documents.plans import is_premium

    return not is_premium(user)


def _template_for(doc_type: str, requested: str | None) -> str:
    keys = [k for k, _ in TEMPLATES_BY_TYPE[doc_type]]
    return requested if requested in keys else keys[0]


def _read_post(request) -> tuple[dict, str, str]:
    """(clean document, template key, page size) from a POST, or BadDocument."""
    raw = request.POST.get("doc", "")
    if len(raw.encode("utf-8")) > settings.MAX_DOC_BYTES:
        raise BadDocument("This document is too large to show. Remove some entries and try again.", 413)
    try:
        doc = clean_document(json.loads(raw or "{}"))
    except json.JSONDecodeError as exc:
        raise BadDocument("The document wasn't readable. Reload the page to restore your last saved copy.") from exc
    except ValueError as exc:
        raise BadDocument(str(exc)) from exc
    template = _template_for(doc["doc_type"], request.POST.get("template"))
    page_size = request.POST.get("page_size") if request.POST.get("page_size") in PAGE_SIZES else "A4"
    return doc, template, page_size


def _error(request, message: str, status: int):
    return render(request, "documents/_preview_error.html", {"message": message}, status=status)


# ---------------------------------------------------------------------------
# Editor
# ---------------------------------------------------------------------------

@require_GET
def editor(request, pk=None):
    document = None
    if pk is not None:
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        document = get_object_or_404(Document, pk=pk, owner=request.user)
        doc_type = document.doc_type
    else:
        doc_type = request.GET.get("type") if request.GET.get("type") in DOC_TYPES else "industry"
        # Signed in with a saved document of this type: open it, unless they asked for a new one
        # or have just signed up with work in this browser (?claim=1).
        if request.user.is_authenticated and not request.GET.get("new") and not request.GET.get("claim"):
            saved = (Document.objects.filter(owner=request.user, parent=None, doc_type=doc_type)
                     .order_by("-updated").first())
            if saved:
                return redirect("documents:edit", pk=saved.pk)
    initial = clean_document(document.data) if document else None
    job = None
    if request.user.is_authenticated and request.GET.get("job", "").isdigit():
        from apps.jobs.models import Job

        job = Job.objects.filter(pk=int(request.GET["job"]), owner=request.user).first()
    example = None
    if not document and request.GET.get("example"):
        from apps.core.examples import BY_SLUG

        found = BY_SLUG.get(request.GET["example"])
        if found and found["doc"]["doc_type"] == doc_type:
            example = found
    template = _template_for(doc_type, document.template if document else
                             (example["template"] if example else request.GET.get("template")))
    ctx = {
        "doc_type": doc_type,
        "document": document,
        "editor_config": {
            "schema": editor_schema(doc_type),
            "schemaVersion": SCHEMA_VERSION,
            "sample": copy.deepcopy(SAMPLES[doc_type]),
            "blank": blank_document(doc_type),
            "initial": initial,
            "documentId": str(document.pk) if document else None,
            "title": document.title if document else "",
            "template": template,
            "pageSize": document.page_size if document else "A4",
            "storageKey": f"seamline.doc.{doc_type}",
            "showFooter": show_footer_for(request.user),
            "signedIn": request.user.is_authenticated,
            "isVersion": bool(document and document.parent_id),
            "canVersion": request.user.is_authenticated and can_add_version(request.user),
            "jobId": job.pk if job else None,
            "example": clean_document(copy.deepcopy(example["doc"])) if example else None,
            "exampleTemplate": example["template"] if example else None,
            "jobDescription": job.description if job else "",
            "maxJd": settings.MAX_JD_CHARS,
            "claim": bool(request.GET.get("claim")) and request.user.is_authenticated and not document,
            "canImport": can_import_publications(request.user),
            "canProgram": can_tailor_program(request.user),
            "locked": sorted(locked_templates(request.user, [k for k, _ in TEMPLATES_BY_TYPE[doc_type]])),
            "urls": {
                "importResume": reverse("documents:import_resume"),
                "claim": reverse("documents:claim"),
                "program": reverse("tailoring:program"),
                "importBibtex": reverse("scholar:import_bibtex"),
                "importOrcid": reverse("scholar:import_orcid"),
                "signup": reverse("account_signup") + "?" + urlencode({"next": f"{reverse('documents:editor')}?type={doc_type}&claim=1"}),
            },
        },
        "family": document.family() if document else [],
        "templates": TEMPLATES_BY_TYPE[doc_type],
        "locked": locked_templates(request.user, [k for k, _ in TEMPLATES_BY_TYPE[doc_type]]),
        "premium": is_premium(request.user),
        "template": template,
    }
    response = render(request, "documents/editor.html", ctx)
    ensure_anon(request, response)
    return response


# ---------------------------------------------------------------------------
# Live preview: partial only, no database, no WeasyPrint, rate-limited
# ---------------------------------------------------------------------------

@require_POST
def preview(request):
    if limited(request, "preview"):
        return _error(request, "The preview is updating too often. It will catch up in a few seconds.", 429)
    try:
        doc, template, page_size = _read_post(request)
    except BadDocument as exc:
        return _error(request, exc.message, exc.status)
    html = render_document_html(template, doc, show_footer=show_footer_for(request.user), web=True)
    return render(request, "documents/_preview.html", {"doc_html": mark_safe(html), "page_size": page_size})  # noqa: S308 - template output, autoescaped


# ---------------------------------------------------------------------------
# Bring in an old resume
# ---------------------------------------------------------------------------

@require_POST
def import_resume(request):
    """An old resume (PDF, Word or pasted text) as an editor document. The file is read and forgotten."""
    from .importer import CannotRead, read_file, read_text

    if limited(request, "import-resume", anon_rate=settings.RATELIMIT_IMPORT, user_rate=settings.RATELIMIT_IMPORT):
        return JsonResponse({"error": "That's a lot of files in a minute. Wait a moment and try again."}, status=429)
    upload = request.FILES.get("file")
    try:
        if upload:
            if upload.size > settings.MAX_RESUME_FILE_BYTES:
                raise CannotRead(f"That file is over {settings.MAX_RESUME_FILE_BYTES // 1_000_000} MB (megabytes). "
                                 "Copy the text out of it and paste it instead.")
            text = read_file(upload.name, upload.read())
        else:
            text = request.POST.get("text", "")
        result = read_text(text)
    except CannotRead as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse({"doc": clean_document(result["doc"]), "leftover": result["leftover"]})


# ---------------------------------------------------------------------------
# PDF export (queued)
# ---------------------------------------------------------------------------

def _owned_job(request, pk) -> ExportJob:
    job = ExportJob.objects.filter(pk=pk).first()
    if job is None:
        raise Http404
    if request.user.is_authenticated and job.owner_id == request.user.pk:
        return job
    if job.owner_id is None and job.owner_key and job.owner_key == anon_key(request):
        return job
    raise Http404  # someone else's file: behave as if it doesn't exist


def _filename(doc: dict) -> str:
    name = slugify((doc.get("basics") or {}).get("name", ""))[:60] or "my"
    return f"{name}-{'cv' if doc['doc_type'] == 'academic' else 'resume'}.pdf"


@require_POST
def export_start(request):
    if limited(request, "export", anon_rate=settings.RATELIMIT_EXPORT, user_rate=settings.RATELIMIT_EXPORT):
        return render(request, "documents/_export_status.html",
                      {"error": "You've made a lot of PDFs in the last hour. Please try again a little later."},
                      status=429)
    try:
        doc, template, page_size = _read_post(request)
    except BadDocument as exc:
        return render(request, "documents/_export_status.html", {"error": exc.message}, status=exc.status)
    if template != "letter" and not can_use_template(request.user, template):
        names = dict(TEMPLATES_BY_TYPE[doc["doc_type"]])
        free = [names[k] for k in names if can_use_template(request.user, k)]
        return render(request, "documents/_export_status.html", {
            "error": f"The {names.get(template, template)} template is part of Premium. You can preview it as much "
                     f"as you like, or switch to {' or '.join(free)} to download free.",
            "premium": True}, status=403)
    if settings.HUEY.get("immediate"):  # no background worker (free hosting), so nothing else tidies up
        clear_old_exports()
    user = request.user if request.user.is_authenticated else None
    key = "" if user else (anon_key(request) or new_anon_key(request))
    job = ExportJob.objects.create(owner=user, owner_key=key, template=template, page_size=page_size,
                                   show_footer=show_footer_for(request.user), filename=_filename(doc), doc=doc)
    run_export(str(job.pk))
    job.refresh_from_db()
    response = render(request, "documents/_export_status.html", {"job": job})
    if not user:
        ensure_anon(request, response)
    return response


@require_GET
def export_status(request, pk):
    return render(request, "documents/_export_status.html", {"job": _owned_job(request, pk)})


@require_POST
def export_word(request):
    """Word (.docx) download for Premium. Built in the request: it takes milliseconds, unlike a PDF."""
    from apps.exports.word import build_docx

    if not is_premium(request.user):
        return HttpResponse("Word export is part of Premium.", status=403, content_type="text/plain")
    if limited(request, "export", anon_rate=settings.RATELIMIT_EXPORT, user_rate=settings.RATELIMIT_EXPORT):
        return HttpResponse("You've made a lot of files in the last hour. Please try again a little later.",
                            status=429, content_type="text/plain")
    try:
        doc, _template, _page = _read_post(request)
    except BadDocument as exc:
        return HttpResponse(exc.message, status=exc.status, content_type="text/plain")
    response = HttpResponse(build_docx(doc), content_type=(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))
    response["Content-Disposition"] = f'attachment; filename="{_filename(doc)[:-4]}.docx"'
    return response


@require_GET
def export_download(request, pk):
    job = _owned_job(request, pk)
    if job.status != ExportJob.DONE or not job.file or not default_storage.exists(job.file):
        raise Http404
    return FileResponse(default_storage.open(job.file, "rb"), as_attachment=True, filename=job.filename,
                         content_type="application/pdf")


# ---------------------------------------------------------------------------
# Saving to an account
# ---------------------------------------------------------------------------

@login_required
@require_POST
def save(request, pk):
    document = get_object_or_404(Document, pk=pk, owner=request.user)
    if limited(request, "save"):
        return JsonResponse({"ok": False, "error": "Saving too often. We'll try again in a moment."}, status=429)
    try:
        doc, template, page_size = _read_post(request)
    except BadDocument as exc:
        return JsonResponse({"ok": False, "error": exc.message}, status=exc.status)
    if doc["doc_type"] != document.doc_type:
        return JsonResponse({"ok": False, "error": "This document can't change type."}, status=400)
    document.data, document.template, document.page_size = doc, template, page_size
    title = (request.POST.get("title") or "").strip()[:120]
    if title:
        document.title = title
    document.save()
    return JsonResponse({"ok": True, "updated": document.updated.isoformat()})


@require_POST
def claim(request):
    """Move the document kept in this browser into the account (after sign-up or sign-in)."""
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "Sign in first."}, status=403)
    if limited(request, "save"):
        return JsonResponse({"ok": False, "error": "Saving too often. Try again in a moment."}, status=429)
    try:
        doc, template, page_size = _read_post(request)
    except BadDocument as exc:
        return JsonResponse({"ok": False, "error": exc.message}, status=exc.status)
    if not can_add_document(request.user):
        saved = Document.objects.filter(owner=request.user, parent=None).order_by("-updated").first()
        return JsonResponse({"ok": False, "url": reverse("documents:edit", args=[saved.pk]),
                             "error": "The free plan keeps one resume or CV in your account, so we opened the one "
                                      "you saved before. The work in this browser is still here."}, status=409)
    name = (doc.get("basics") or {}).get("name") or ""
    kind = "CV" if doc["doc_type"] == "academic" else "Resume"
    title = (request.POST.get("title") or "").strip()[:120] or (f"{name}: {kind}" if name else f"My {kind.lower()}")
    document = Document.objects.create(owner=request.user, title=title, doc_type=doc["doc_type"], data=doc,
                                       template=template, page_size=page_size)
    return JsonResponse({"ok": True, "url": reverse("documents:edit", args=[document.pk])})


@login_required
@require_POST
def save_version(request, pk):
    """Save the tailored text as a new version of this document, and track the job."""
    from apps.jobs.models import Job

    document = get_object_or_404(Document, pk=pk, owner=request.user)
    if not can_add_version(request.user):
        return JsonResponse({"ok": False, "error": "Tailored versions are part of Premium."}, status=403)
    if limited(request, "save"):
        return JsonResponse({"ok": False, "error": "Saving too often. Try again in a moment."}, status=429)
    try:
        doc, template, page_size = _read_post(request)
    except BadDocument as exc:
        return JsonResponse({"ok": False, "error": exc.message}, status=exc.status)
    if doc["doc_type"] != document.doc_type:
        return JsonResponse({"ok": False, "error": "This document can't change type."}, status=400)
    title = (request.POST.get("title") or "").strip()[:120] or "Tailored version"
    version = document.make_version(title)
    version.data, version.template, version.page_size = doc, template, page_size
    version.save()
    job_id = request.POST.get("job", "")
    job = Job.objects.filter(pk=int(job_id), owner=request.user).first() if job_id.isdigit() else None
    if job is None:
        job = Job(owner=request.user, role=(request.POST.get("role") or title)[:160],
                  company=(request.POST.get("company") or "")[:160],
                  description=(request.POST.get("jd") or "")[: settings.MAX_JD_CHARS])
    job.document = version
    job.save()
    return JsonResponse({"ok": True, "url": reverse("documents:edit", args=[version.pk]) + f"?job={job.pk}"})


@login_required
@require_POST
def delete(request, pk):
    """Delete a document. Deleting a base document deletes its tailored versions too."""
    from django.contrib import messages

    document = get_object_or_404(Document, pk=pk, owner=request.user)
    versions = document.versions.count()
    title = document.title
    document.delete()
    extra = f" and its {versions} tailored version{'s' if versions != 1 else ''}" if versions else ""
    messages.success(request, f"Deleted “{title}”{extra}.")
    return redirect("dashboard")
