"""Small UI helpers for templates.

{% icon "check" "size-4 text-ink-500" %} inlines a Lucide icon (ISC licence,
files in static/img/icons/). Icons are decorative (aria-hidden) unless a label
is given: {% icon "x" "size-4" label="Remove" %}.
"""
import re
from functools import lru_cache
from pathlib import Path

from django import template
from django.conf import settings
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()
ICON_DIR = Path(settings.BASE_DIR) / "static" / "img" / "icons"
_INNER = re.compile(r"<svg[^>]*>(.*)</svg>", re.S)
_DROP = re.compile(r"<metadata\b.*?</metadata>|<!--.*?-->", re.S)  # file-sync tools may add provenance metadata


@lru_cache(maxsize=256)
def _inner(name: str) -> str:
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError(f"bad icon name {name!r}")
    raw = (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")
    return " ".join(_DROP.sub("", _INNER.search(raw).group(1)).split())


@register.simple_tag
def icon(name, css="size-5", label=None, stroke="2"):
    a11y = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true" focusable="false"'
    return mark_safe(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="{escape(stroke)}" stroke-linecap="round" stroke-linejoin="round" class="{escape(css)}" {a11y}>'
        f"{_inner(name)}</svg>"
    )


@register.filter
def n(value):
    """A number in the reader's language: Bangla digits on the Bangla interface."""
    from django.utils.translation import get_language

    from apps.documents.localize import digits

    return digits(value, "bn" if (get_language() or "").startswith("bn") else "en")
