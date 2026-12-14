"""Account behaviour: sign-up closes during maintenance; deleting an account removes everything."""
from __future__ import annotations

from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings


class AccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return not getattr(settings, "MAINTENANCE_MODE", False)


def delete_user_data(user) -> dict:
    """Delete an account and every record that belongs to it. Returns counts for the log."""
    from django.core.files.storage import default_storage

    from apps.exports.models import ExportJob

    counts = {"documents": user.documents.count()}
    # Finished PDFs on disk first, then the rows (documents, jobs, letters and exports cascade).
    for job in ExportJob.objects.filter(owner=user).exclude(file=""):
        try:
            default_storage.delete(job.file)
        except OSError:
            pass
    user.delete()
    return counts
