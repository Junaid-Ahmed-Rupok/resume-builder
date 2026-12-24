"""What the free plan includes, in one place.

Free: one resume or CV, built and downloaded with a small "Made with" footer
line, and up to FREE_JOBS jobs in the tracker. Tailoring analysis (the score
and suggestions) is free to try. Premium adds unlimited tailored versions,
more jobs, all templates, cover letters, program and professor tailoring,
BibTeX/ORCID import, Word export and no footer.

`is_premium` reads the Premium access record that apps.billing writes when a pass is paid for.
"""
from __future__ import annotations

from django.conf import settings

FREE_DOCUMENTS = 1
FREE_JOBS = 5
FREE_TEMPLATES = {"modern", "bd", "academic"}   # Modern, the Bangladesh format and the academic CV


def is_premium(user) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(settings, "PREMIUM_FOR_EVERYONE", False):  # local testing only
        return True
    sub = getattr(user, "subscription", None)
    return bool(sub and sub.is_active())


def can_add_document(user) -> bool:
    from .models import Document

    return is_premium(user) or Document.objects.filter(owner=user, parent=None).count() < FREE_DOCUMENTS


def can_add_version(user) -> bool:
    return is_premium(user)


def can_add_job(user) -> bool:
    from apps.jobs.models import Job

    return is_premium(user) or Job.objects.filter(owner=user).count() < FREE_JOBS


def can_use_template(user, key: str) -> bool:
    return is_premium(user) or key in FREE_TEMPLATES


def locked_templates(user, keys) -> set[str]:
    """Templates this person can preview but not download (they need Premium)."""
    return set() if is_premium(user) else {k for k in keys if k not in FREE_TEMPLATES}


def can_use_cover_letters(user) -> bool:
    return is_premium(user)


def can_import_publications(user) -> bool:
    return is_premium(user)


def can_tailor_program(user) -> bool:
    return is_premium(user)
