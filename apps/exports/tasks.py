"""Background PDF generation (concurrency set by PDF_WORKERS, default 1)."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from huey import crontab
from huey.contrib.djhuey import db_periodic_task, db_task

from .pdf import html_to_pdf, render_document_html

log = logging.getLogger(__name__)


def make_pdf(template_key: str, doc: dict, page_size: str = "A4", show_footer: bool = True) -> bytes:
    html = render_document_html(template_key, doc, show_footer=show_footer)
    return html_to_pdf(html, page_size=page_size)


@db_task()
def run_export(job_id: str) -> None:
    from .models import ExportJob

    job = ExportJob.objects.filter(pk=job_id, status=ExportJob.PENDING).first()
    if job is None:
        return
    job.status = ExportJob.RUNNING
    job.save(update_fields=["status"])
    try:
        pdf = make_pdf(job.template, job.doc, job.page_size, job.show_footer)
        name = default_storage.save(f"exports/{job.pk}.pdf", ContentFile(pdf))
        job.file, job.status = name, ExportJob.DONE
    except Exception:  # noqa: BLE001 - log it, tell the person plainly
        log.exception("PDF export %s failed", job.pk)
        job.status, job.error = ExportJob.FAILED, "We couldn't make this PDF. Try again, or try another template."
    job.doc = {}
    job.finished = timezone.now()
    job.save(update_fields=["file", "status", "error", "doc", "finished"])


@db_periodic_task(crontab(minute="*/15"))
def delete_old_exports() -> int:
    return clear_old_exports()


def clear_old_exports() -> int:
    from .models import ExportJob

    cutoff = timezone.now() - timedelta(minutes=getattr(settings, "EXPORT_KEEP_MINUTES", 60))
    n = 0
    for job in ExportJob.objects.filter(created__lt=cutoff):
        if job.file and default_storage.exists(job.file):
            default_storage.delete(job.file)
        job.delete()
        n += 1
    return n
