import uuid

from django.conf import settings
from django.db import models


class Document(models.Model):
    """A resume or CV saved to someone's account. Anonymous work never reaches
    this table: it stays in the browser until the person signs up."""

    DOC_TYPES = [("industry", "Resume"), ("academic", "Academic CV")]
    PAGE_SIZES = [("A4", "A4"), ("Letter", "US Letter")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=120, default="My resume")
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES, default="industry")
    template = models.CharField(max_length=20, default="modern")
    page_size = models.CharField(max_length=10, choices=PAGE_SIZES, default="A4")
    data = models.JSONField(default=dict)
    # A tailored version points at the document it was copied from (its base).
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="versions")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated"]

    def __str__(self):
        return self.title

    @property
    def base(self) -> "Document":
        return self.parent or self

    def family(self):
        """The base document and all its tailored versions, base first."""
        base = self.base
        return [base, *base.versions.order_by("-updated")]

    def make_version(self, title: str) -> "Document":
        base = self.base
        return Document.objects.create(owner=self.owner, title=title[:120] or "Tailored version", doc_type=self.doc_type,
                                       template=self.template, page_size=self.page_size, data=self.data, parent=base)
