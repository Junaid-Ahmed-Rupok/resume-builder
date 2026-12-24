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


@register.simple_tag
def docspan(start, end, lang):
    """"Mar 2023 – Present", or just the one date there is."""
    from apps.documents.localize import date_text

    return " – ".join(x for x in (date_text(start, lang), date_text(end, lang)) if x)


@register.filter
def accent_style(accent):
    """A style attribute that sets the document's colour theme. Only colours from schema.ACCENTS count."""
    from django.utils.safestring import mark_safe

    from ..schema import ACCENTS

    if accent not in ACCENTS:
        return ""
    rgb = [int(accent[i:i + 2], 16) for i in (1, 3, 5)]

    def tint(share):
        return "rgb(" + ",".join(str(round(c + (255 - c) * share)) for c in rgb) + ")"

    return mark_safe(f' style="--accent:{accent};--accent-soft:{tint(.88)};--accent-softer:{tint(.94)}"')
