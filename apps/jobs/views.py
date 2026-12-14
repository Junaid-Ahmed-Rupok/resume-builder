"""Job tracker and cover letters (signed-in features)."""
from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.documents.models import Document
from apps.documents.plans import FREE_JOBS, can_add_job, can_add_version, can_use_cover_letters, is_premium
from apps.documents.schema import clean_document

from . import letters
from .forms import CoverLetterForm, JobForm
from .models import CoverLetter, Job


def _base_document(user) -> Document | None:
    return Document.objects.filter(owner=user, parent=None).order_by("-updated").first()


@login_required
def job_list(request):
    jobs = list(Job.objects.filter(owner=request.user).select_related("document"))
    columns = [{"key": k, "name": label, "jobs": [j for j in jobs if j.status == k]} for k, label in Job.STATUSES]
    return render(request, "jobs/list.html", {
        "columns": columns, "jobs": jobs, "statuses": Job.STATUSES, "active": "tracker",
        "can_add": can_add_job(request.user), "free_jobs": FREE_JOBS, "premium": is_premium(request.user),
        "today": timezone.localdate(),
    })


@login_required
def job_edit(request, pk=None):
    job = get_object_or_404(Job, pk=pk, owner=request.user) if pk else None
    if job is None and not can_add_job(request.user):
        messages.error(request, f"The free plan tracks up to {FREE_JOBS} jobs. Premium tracks as many as you like.")
        return redirect("jobs:list")
    form = JobForm(request.POST or None, instance=job, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.owner = request.user
        obj.save()
        messages.success(request, "Job saved.")
        return redirect("jobs:list")
    return render(request, "jobs/edit.html", {"form": form, "job": job, "active": "tracker"})


@login_required
@require_POST
def job_status(request, pk):
    job = get_object_or_404(Job, pk=pk, owner=request.user)
    if request.POST.get("status") in dict(Job.STATUSES):
        job.status = request.POST["status"]
        job.save(update_fields=["status", "updated"])
    if request.headers.get("HX-Request"):
        return render(request, "jobs/_card.html", {"j": job, "statuses": Job.STATUSES, "today": timezone.localdate()})
    return redirect("jobs:list")


@login_required
@require_POST
def job_delete(request, pk):
    job = get_object_or_404(Job, pk=pk, owner=request.user)
    job.delete()
    messages.success(request, "Job removed. Its resume version is still in My documents.")
    return redirect("jobs:list")


@login_required
@require_POST
def job_tailor(request, pk):
    """"Tailor a new version for this job": copy the base resume and open it with the job post loaded."""
    job = get_object_or_404(Job, pk=pk, owner=request.user)
    base = (job.document.base if job.document else None) or _base_document(request.user)
    if base is None:
        messages.info(request, "Save a resume to your account first, then tailor it for this job.")
        return redirect(reverse("documents:editor"))
    if not can_add_version(request.user):
        # Free plan: tailor the one resume directly.
        return redirect(reverse("documents:edit", args=[base.pk]) + f"?job={job.pk}")
    title = ", ".join(x for x in (job.company, job.role) if x)[:120]
    version = base.make_version(title)
    job.document = version
    job.save(update_fields=["document", "updated"])
    return redirect(reverse("documents:edit", args=[version.pk]) + f"?job={job.pk}")


# ---------------------------------------------------------------------------
# Cover letters
# ---------------------------------------------------------------------------

def _premium_only(request):
    messages.info(request, "Cover letters are part of Premium.")
    return redirect("/pricing/")


@login_required
def letter_list(request):
    return render(request, "jobs/letters.html", {
        "letters": CoverLetter.objects.filter(owner=request.user).select_related("job"),
        "jobs": Job.objects.filter(owner=request.user), "styles": letters.STYLES,
        "allowed": can_use_cover_letters(request.user), "active": "tracker",
    })


@login_required
@require_POST
def letter_new(request):
    if not can_use_cover_letters(request.user):
        return _premium_only(request)
    job = None
    if request.POST.get("job", "").isdigit():
        job = Job.objects.filter(pk=int(request.POST["job"]), owner=request.user).first()
    style = request.POST.get("style") if request.POST.get("style") in letters.STYLE_KEYS else "direct"
    document = (job.document if job and job.document else None) or _base_document(request.user)
    doc = clean_document(document.data) if document else None
    skills: list[str] = []
    if job and job.description and doc:
        from apps.tailoring.engine import JDTooLongError, analyze_jd, score_match

        try:
            match = score_match(analyze_jd(job.description, max_chars=settings.MAX_JD_CHARS), doc)
            skills = [r.keyword.label for r in match.results if r.status == "matched"
                      and r.keyword.category in ("tool", "skill")]
        except JDTooLongError:
            pass
    d = letters.draft(style, role=job.role if job else "", company=job.company if job else "", skills=skills, doc=doc)
    letter = CoverLetter.objects.create(
        owner=request.user, job=job, style=style, body=d["body"], greeting=d["greeting"], closing=d["closing"],
        recipient=d["recipient"], title=(str(job) if job else "Cover letter")[:160])
    return redirect("jobs:letter_edit", pk=letter.pk)


@login_required
def letter_edit(request, pk):
    letter = get_object_or_404(CoverLetter, pk=pk, owner=request.user)
    if not can_use_cover_letters(request.user):
        return _premium_only(request)
    form = CoverLetterForm(request.POST or None, instance=letter)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Letter saved.")
        return redirect("jobs:letter_edit", pk=letter.pk)
    return render(request, "jobs/letter_edit.html", {"form": form, "letter": letter, "active": "tracker",
                                                    "has_brackets": "[" in letter.body})


@login_required
@require_POST
def letter_delete(request, pk):
    get_object_or_404(CoverLetter, pk=pk, owner=request.user).delete()
    messages.success(request, "Letter deleted.")
    return redirect("jobs:letters")


def letter_document(letter: CoverLetter) -> dict:
    """The JSON the letter template renders (contact details from the person's resume)."""
    base = _base_document(letter.owner)
    basics = clean_document(base.data)["basics"] if base else {}
    return {
        "doc_type": "letter",
        "basics": {k: basics.get(k, "") for k in ("name", "email", "phone", "location", "links")},
        "letter": {
            "date": f"{timezone.localdate().day} {timezone.localdate():%B %Y}",
            "recipient": letter.recipient, "greeting": letter.greeting, "closing": letter.closing,
            "paragraphs": [p.strip() for p in letter.body.split("\n\n") if p.strip()],
        },
    }


@login_required
@require_POST
def letter_pdf(request, pk):
    from apps.documents.limits import limited
    from apps.documents.views import show_footer_for
    from apps.exports.models import ExportJob
    from apps.exports.tasks import run_export

    letter = get_object_or_404(CoverLetter, pk=pk, owner=request.user)
    if not can_use_cover_letters(request.user):
        return _premium_only(request)
    if limited(request, "export", anon_rate=settings.RATELIMIT_EXPORT, user_rate=settings.RATELIMIT_EXPORT):
        return render(request, "documents/_export_status.html",
                      {"error": "You've made a lot of PDFs in the last hour. Please try again a little later."},
                      status=429)
    from django.utils.text import slugify

    job = ExportJob.objects.create(owner=request.user, template="letter", page_size=request.POST.get("page_size", "A4")
                                   if request.POST.get("page_size") in ("A4", "Letter") else "A4",
                                   show_footer=show_footer_for(request.user), doc=letter_document(letter),
                                   filename=f"{slugify(letter.title)[:60] or 'cover'}-letter.pdf")
    run_export(str(job.pk))
    job.refresh_from_db()
    return render(request, "documents/_export_status.html", {"job": job})
