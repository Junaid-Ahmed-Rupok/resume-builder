import uuid

from django.conf import settings
from django.db import models


class ExportJob(models.Model):
    """One queued PDF. The finished file lives in storage for a short time
    (EXPORT_KEEP_MINUTES), then a periodic task deletes it and this row."""

    PENDING, RUNNING, DONE, FAILED = "pending", "running", "done", "failed"
    STATUSES = [(PENDING, "Waiting"), (RUNNING, "Making the PDF"), (DONE, "Ready"), (FAILED, "Failed")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE)
    owner_key = models.CharField(max_length=64, db_index=True, help_text="Browser id for anonymous downloads.")
    template = models.CharField(max_length=20)
    page_size = models.CharField(max_length=10, default="A4")
    show_footer = models.BooleanField(default=True)
    filename = models.CharField(max_length=160, default="resume.pdf")
    doc = models.JSONField(default=dict, help_text="Cleared once the PDF is made.")
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    file = models.CharField(max_length=200, blank=True)
    error = models.CharField(max_length=300, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created"]
