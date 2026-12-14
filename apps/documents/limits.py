"""Rate limits shared by the editor endpoints.

Anonymous people are counted per browser (the `sl_anon` cookie, or the IP
address when there is no cookie yet) AND per IP address; signed-in people per
account. All rates come from settings, so they can be changed in .env.
"""
from __future__ import annotations

import re
import secrets

from django.conf import settings
from django_ratelimit.core import is_ratelimited

ANON_COOKIE = "sl_anon"
_ANON_RE = re.compile(r"^[a-f0-9]{32}$")
ANON_MAX_AGE = 60 * 60 * 24 * 365


def anon_key(request) -> str:
    """This browser's anonymous id, or "" if it has none (or a malformed one)."""
    value = request.COOKIES.get(ANON_COOKIE, "")
    return value if _ANON_RE.match(value) else ""


def new_anon_key(request) -> str:
    """Make an id for a browser that has none; ensure_anon() then sets the cookie."""
    if not getattr(request, "_new_anon_key", ""):
        request._new_anon_key = secrets.token_hex(16)
    return request._new_anon_key


def ensure_anon(request, response) -> str:
    """Give this browser an anonymous id cookie if it has none. Returns the id."""
    key = anon_key(request)
    if key:
        return key
    key = new_anon_key(request)
    response.set_cookie(ANON_COOKIE, key, max_age=ANON_MAX_AGE, httponly=True, samesite="Lax",
                        secure=not settings.DEBUG)
    return key


def _browser_or_ip(group, request):
    return anon_key(request) or "ip:" + request.META.get(getattr(settings, "RATELIMIT_IP_META_KEY", "REMOTE_ADDR"), "")


def limited(request, group: str, *, anon_rate: str | None = None, user_rate: str | None = None) -> bool:
    """True when this request is over a limit. Counts the request either way."""
    if request.user.is_authenticated:
        return is_ratelimited(request, group=group, key="user", rate=user_rate or settings.RATELIMIT_USER,
                              increment=True)
    over_browser = is_ratelimited(request, group=group, key=_browser_or_ip,
                                  rate=anon_rate or settings.RATELIMIT_ANON_SESSION, increment=True)
    over_ip = is_ratelimited(request, group=group + "-ip", key="ip", rate=settings.RATELIMIT_ANON_IP, increment=True)
    return over_browser or over_ip
