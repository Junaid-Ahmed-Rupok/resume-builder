"""Periodic jobs run by the huey worker."""
import logging

from django.conf import settings
from huey import crontab
from huey.contrib.djhuey import db_periodic_task

log = logging.getLogger(__name__)


@db_periodic_task(crontab(hour="21", minute="0"))  # 21:00 UTC = 3 AM in Dhaka
def nightly_backup():
    if not settings.BACKUPS_ENABLED:
        return None
    from apps.core.backups import run_backup

    try:
        return run_backup()
    except Exception:  # noqa: BLE001 - Sentry and the logs pick this up
        log.exception("Nightly backup failed")
        raise
