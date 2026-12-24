"""Tell the site's owner that someone is buying: Telegram and email, whichever is set up."""
from __future__ import annotations

import logging

import requests
from django.conf import settings
from django.core.mail import send_mail

log = logging.getLogger(__name__)


def notify_owner(subject: str, text: str) -> None:
    """Never lets a failed message break a purchase."""
    if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID:
        try:
            requests.post(f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                          json={"chat_id": settings.TELEGRAM_CHAT_ID, "text": f"{subject}\n{text}"}, timeout=4)
        except requests.RequestException as exc:
            log.warning("Telegram message failed: %s", type(exc).__name__)  # the full error would show the token
    if settings.OWNER_EMAIL:
        try:
            send_mail(subject, text, None, [settings.OWNER_EMAIL])
        except Exception:  # noqa: BLE001 - email servers fail in many ways
            log.exception("Owner email failed")
