"""One rendering path: the same Django template feeds the live preview (HTML)
and the PDF (WeasyPrint). Never call html_to_pdf inside a web request; use the
background task in tasks.py."""
from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

TEMPLATES = {
    "modern": "documents/modern.html",
    "classic": "documents/classic.html",
    "minimal": "documents/minimal.html",
    "bd": "documents/bd.html",
    "bold": "documents/bold.html",
    "sidebar": "documents/sidebar.html",
    "academic": "documents/academic.html",
    "letter": "documents/letter.html",
}

PUB_GROUPS = [("journal", "Journal articles"), ("conference", "Conference papers"), ("chapter", "Book chapters"),
              ("preprint", "Preprints"), ("thesis", "Theses"), ("other", "Other publications")]


def document_context(doc: dict, *, show_footer: bool = True, web: bool = False) -> dict:
    """Everything a document template needs, derived from the JSON document. `web`: for a browser, not a PDF."""
    ctx = {"doc": doc, "show_footer": show_footer, "web": web, "site_name": getattr(settings, "SITE_NAME", "Seamline")}
    pubs = doc.get("publications") or []
    pub_name = (doc.get("basics") or {}).get("pub_name") or ""
    style = doc.get("cite_style") or "apa"
    if pubs:
        from apps.scholar.cite import format_reference, to_html

        def ref(p):
            authors = p.get("authors") or []
            me = pub_name or (authors[p["me"]] if isinstance(p.get("me"), int) and p["me"] < len(authors) else "")
            return {**p, "html": mark_safe(to_html(format_reference(p, style, me)))}  # noqa: S308 - escaped in to_html

        pubs = [ref(p) for p in pubs]
        grouped, n = [], 1
        for kind, label in PUB_GROUPS:
            items = [p for p in pubs if p.get("kind") == kind]
            if items:
                grouped.append({"label": label, "items": items, "start": n})
                n += len(items)
        ctx["pubs_grouped"] = grouped
    return ctx


def render_document_html(template_key: str, doc: dict, **kw) -> str:
    return render_to_string(TEMPLATES[template_key], document_context(doc, **kw))


def _make_url_fetcher():
    """WeasyPrint may read only our own /static/ files and data: URIs.

    Anything else (http, other local files) is refused, so text a user types
    can never make the PDF renderer fetch from the network or read the server's disk.
    """
    from weasyprint.urls import URLFetcher

    static_root = (Path(settings.BASE_DIR) / "static").resolve()

    class StaticOnlyFetcher(URLFetcher):
        def fetch(self, url, headers=None):
            prefix = "file:///static/"
            if url.startswith("data:"):
                return super().fetch(url, headers)
            if url.startswith(prefix):
                path = (static_root / url[len(prefix):].split("?")[0]).resolve()
                if static_root in path.parents and path.is_file():
                    return super().fetch(path.as_uri(), headers)
            raise ValueError(f"Blocked resource in document: {url[:80]}")

    return StaticOnlyFetcher(allowed_protocols={"file", "data"})


def html_to_document(html: str, *, page_size: str = "A4"):
    from weasyprint import CSS, HTML  # heavy import, keep it lazy

    size = {"A4": "A4", "Letter": "letter"}[page_size]
    page_css = CSS(string=f"@page {{ size: {size} !important; }}")
    return HTML(string=html, base_url="file:///", url_fetcher=_make_url_fetcher()).render(stylesheets=[page_css])


def html_to_pdf(html: str, *, page_size: str = "A4") -> bytes:
    return html_to_document(html, page_size=page_size).write_pdf()
