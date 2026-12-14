from django.core.exceptions import ValidationError
from django.db import models

CATEGORIES = [
    ("tool", "Tool or product"),
    ("skill", "Skill"),
    ("soft", "Soft skill"),
    ("domain", "Domain or field"),
    ("qualification", "Qualification or certificate"),
]


class SkillTerm(models.Model):
    """An extra dictionary term added in the admin, merged into the built-in list."""

    label = models.CharField(max_length=80, help_text="How it should appear, e.g. 'Odoo'.")
    category = models.CharField(max_length=20, choices=CATEGORIES, default="tool")
    group = models.CharField(
        max_length=40, blank=True,
        help_text="Related tools share a group, e.g. 'erp', 'db', 'viz'. Leave blank if unsure.",
    )
    aliases = models.TextField(blank=True, help_text="Other ways job posts write it, one per line.")
    evidence = models.TextField(
        blank=True,
        help_text="Words in a bullet that show this skill without naming it, one per line (e.g. 'dashboard').",
    )
    active = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["label"]
        constraints = [models.UniqueConstraint(fields=["label"], name="unique_skill_label")]

    def __str__(self):
        return self.label

    def clean(self):
        from .text import phrase_key

        if not phrase_key(self.label):
            raise ValidationError({"label": "Use at least one letter or digit."})

    @staticmethod
    def _lines(text: str) -> tuple[str, ...]:
        return tuple(x.strip() for x in text.splitlines() if x.strip())

    def to_skill(self):
        from .skills import S

        return S(self.label, self.category, self.group or f"custom-{self.pk}", *self._lines(self.aliases),
                 evidence=tuple(x.lower() for x in self._lines(self.evidence)))
