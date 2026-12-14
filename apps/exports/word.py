"""Word (.docx) export, a Premium feature.

Built straight from the cleaned document JSON with python-docx, as one plain
single-column file that applicant tracking systems read well and people can
edit in Word or Google Docs. It is not a copy of the PDF layout: Word cannot
reproduce WeasyPrint's typography, so we keep it simple and tidy instead.
Small and fast, so it runs inside the request (no queue needed).
"""
from __future__ import annotations

import io

from docx import Document as Docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from apps.documents.localize import date_text, heading as bn_heading
from apps.documents.schema import SECTIONS

INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x4B, 0x55, 0x63)
PUB_GROUPS = [("journal", "Journal articles"), ("conference", "Conference papers"), ("chapter", "Book chapters"),
              ("preprint", "Preprints"), ("thesis", "Theses"), ("other", "Other publications")]


def _font(doc, lang: str) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    style.font.color.rgb = INK
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(fonts)
    # Bangla text uses the complex-script font slot.
    fonts.set(qn("w:cs"), "Noto Sans Bengali")
    fonts.set(qn("w:ascii"), "Calibri")
    fonts.set(qn("w:hAnsi"), "Calibri")
    pf = style.paragraph_format
    pf.space_after = Pt(2)
    pf.space_before = Pt(0)
    for section in doc.sections:
        section.left_margin = section.right_margin = Pt(54)
        section.top_margin = section.bottom_margin = Pt(48)


def _label(text: str, lang: str) -> str:
    return bn_heading(text, lang)


def _heading(doc, text: str, lang: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(_label(text, lang).upper() if lang != "bn" else _label(text, lang))
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = INK


def _line(doc, *parts, size=None, muted=False, keep=False):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = keep
    for text, bold in parts:
        if not text:
            continue
        r = p.add_run(text)
        r.bold = bold
        if size:
            r.font.size = Pt(size)
        if muted:
            r.font.color.rgb = MUTED
    return p


def _bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(item, style="List Bullet")
        p.paragraph_format.space_after = Pt(1)


def _dates(item, lang="en") -> str:
    start, end = date_text(item.get("start", ""), lang), date_text(item.get("end", ""), lang)
    return f"{start} – {end}" if start and end else start or end


def _entry(doc, title: str, sub: str, when: str):
    head = [(title, True)]
    if sub:
        head.append((f", {sub}" if title else sub, False))
    p = _line(doc, *head, keep=True)
    if when:
        r = p.add_run(f"  |  {when}")
        r.font.color.rgb = MUTED


def _publications(doc, pubs, d):
    from apps.scholar.cite import format_reference

    style = d.get("cite_style") or "apa"
    pub_name = (d.get("basics") or {}).get("pub_name") or ""
    n = 1
    for kind, label in PUB_GROUPS:
        items = [p for p in pubs if p.get("kind") == kind]
        if not items:
            continue
        _line(doc, (label, True), size=10, keep=True)
        for pub in items:
            authors = pub.get("authors") or []
            me = pub_name or (authors[pub["me"]] if isinstance(pub.get("me"), int) and pub["me"] < len(authors)
                              else "")
            para = doc.add_paragraph()
            para.paragraph_format.left_indent = Pt(18)
            para.paragraph_format.first_line_indent = Pt(-18)
            if style == "ieee":
                para.add_run(f"[{n}] ")
            for text, s in format_reference(pub, style, me):
                r = para.add_run(text)
                r.italic = s == "i"
                r.bold = s == "b"
            n += 1


def build_docx(d: dict) -> bytes:
    """A .docx file for one cleaned document (industry resume or academic CV)."""
    lang = d.get("lang") or "en"
    doc = Docx()
    _font(doc, lang)
    basics = d.get("basics") or {}

    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = name.add_run(basics.get("name") or "Your name")
    r.bold, r.font.size = True, Pt(20)
    if basics.get("name_bn"):
        _line(doc, (basics["name_bn"], False), size=12)
    if basics.get("headline"):
        _line(doc, (basics["headline"], False), size=12, muted=True)
    contact = [basics.get(k) for k in ("email", "phone", "location") if basics.get(k)]
    contact += [link["url"] for link in basics.get("links") or []]
    if contact:
        _line(doc, ("  ·  ".join(contact), False), size=9.5, muted=True)

    for section in SECTIONS[d.get("doc_type", "industry")]:
        key, kind = section["key"], section["kind"]
        if key == "basics":
            continue
        if key == "summary":
            if basics.get("summary"):
                _heading(doc, "Summary", lang)
                doc.add_paragraph(basics["summary"])
            continue
        value = d.get(key)
        if not value:
            continue
        _heading(doc, section["title"], lang)
        if key == "publications":
            _publications(doc, value, d)
        elif kind == "strings":
            _bullets(doc, value)
        elif kind == "pairs":
            for label, val in value:
                _line(doc, (f"{label}: " if label else "", True), (val, False))
        elif key == "skills":
            for group in value:
                _line(doc, (f"{group.get('group')}: " if group.get("group") else "", True),
                      (", ".join(group.get("items") or []), False))
        else:
            for item in value:
                title = item.get("role") or item.get("degree") or item.get("name") or item.get("title") \
                    or item.get("course") or ""
                sub = item.get("company") or item.get("school") or item.get("org") or item.get("funder") \
                    or item.get("where") or ""
                when = _dates(item, lang) or item.get("year") or item.get("years") or item.get("terms") or ""
                _entry(doc, title, sub, when)
                extra = [item.get(k) for k in ("location", "link", "details", "role" if key == "grants" else "",
                                                "amount", "email") if k and item.get(k)]
                if key in ("references",) and item.get("title"):
                    extra = [x for x in [item.get("title"), item.get("email")] if x]
                if extra:
                    _line(doc, (" · ".join(extra), False), size=9.5, muted=True)
                if item.get("bullets"):
                    _bullets(doc, item["bullets"])

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
