from django.conf import settings
from django.db import models


class Job(models.Model):
    """One job someone is applying for, with the resume version they sent."""

    SAVED, APPLIED, INTERVIEW, OFFER, REJECTED = "saved", "applied", "interview", "offer", "rejected"
    STATUSES = [(SAVED, "Saved"), (APPLIED, "Applied"), (INTERVIEW, "Interview"), (OFFER, "Offer"),
                (REJECTED, "Rejected")]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="jobs")
    company = models.CharField(max_length=160, blank=True)
    role = models.CharField(max_length=160)
    url = models.URLField(max_length=500, blank=True)
    description = models.TextField(blank=True, help_text="The job post, for tailoring.")
    status = models.CharField(max_length=12, choices=STATUSES, default=SAVED)
    follow_up = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="jobs", help_text="The resume version used for this job.")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated"]

    def __str__(self):
        return f"{self.role} · {self.company}" if self.company else self.role


class CoverLetter(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cover_letters")
    job = models.ForeignKey(Job, null=True, blank=True, on_delete=models.SET_NULL, related_name="cover_letters")
    title = models.CharField(max_length=160)
    style = models.CharField(max_length=20, default="direct")
    recipient = models.CharField(max_length=300, blank=True, help_text="Name, team and company, one per line.")
    greeting = models.CharField(max_length=160, default="Dear Hiring Manager,")
    body = models.TextField()
    closing = models.CharField(max_length=80, default="Kind regards,")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated"]

    def __str__(self):
        return self.title
