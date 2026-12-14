from django import template

from ..schema import safe_url as _safe_url

register = template.Library()


@register.filter
def safe_url(value):
    """Only http(s) and mailto links reach a page or PDF."""
    return _safe_url(str(value or ""))


@register.filter
def docdate(value, lang):
    """A date as it should read in this document's language."""
    from apps.documents.localize import date_text

    return date_text(value, lang)


@register.filter
def doclabel(value, lang):
    """A heading in this document's language."""
    from apps.documents.localize import heading

    return heading(value, lang)


@register.filter
def docnum(value, lang):
    from apps.documents.localize import digits

    return digits(value, lang)
