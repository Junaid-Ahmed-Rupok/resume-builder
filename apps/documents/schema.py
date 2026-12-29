"""The document JSON schema (version 1): what the editor shows, and what the
server accepts.

One description drives three things: the editor form (sent to the browser as
JSON), `clean_document()` (which drops anything unknown and caps sizes before
a template ever sees it), and `upgrade()` for older saved documents.

Field types:
  text, email, url, textarea   one string
  select                       one string from `options`
  lines                        list of strings, edited one per row (bullets, interests)
  csv                          list of strings, edited as "a, b, c" (skill items)
  authors                      list of strings, edited one per line ("Jahan, N.")
  pairs                        list of [label, value]
  links                        list of {label, url}
"""
from __future__ import annotations

import copy
import re
from typing import Any

SCHEMA_VERSION = 1
CITE_STYLES = ("apa", "ieee")
DOC_TYPES = ("industry", "academic")
TEMPLATES_BY_TYPE = {
    "industry": [("modern", "Modern"), ("classic", "Classic"), ("minimal", "Minimal"), ("bd", "Bangladesh"),
                 ("bold", "Bold"), ("sidebar", "Sidebar")],
    "academic": [("academic", "Academic")],
}
LANGS = ("en", "bn")
# Colour themes, the same eight as the offline apps. "" keeps the template's own colour.
ACCENTS = ("#4338CA", "#006A4E", "#E11D48", "#C2410C", "#0F766E", "#9333EA", "#2563EB", "#1F2937")

MAX_STR = 2_000          # any one field
MAX_LIST = 60            # entries in a section
MAX_LINES = 40           # bullets in an entry
MAX_PUBLICATIONS = 400


def F(key, label, type="text", *, tip="", placeholder="", options=None, wide=False, max_len=MAX_STR):
    out = {"key": key, "label": label, "type": type, "tip": tip, "placeholder": placeholder, "wide": wide,
           "max": max_len}
    if options:
        out["options"] = options
    return out


BASICS = [
    F("name", "Full name", placeholder="Ayesha Rahman", max_len=120),
    F("headline", "Headline", placeholder="Data Analyst", tip="The job you want, in the words job posts use.",
      max_len=160),
    F("email", "Email", "email", placeholder="you@example.com", max_len=200),
    F("phone", "Phone", placeholder="+880 1700-000000", max_len=60),
    F("location", "City", placeholder="Dhaka, Bangladesh", max_len=200),
    F("links", "Links", "links", tip="LinkedIn, GitHub or a portfolio. Only http(s) links are kept.", wide=True),
]

INDUSTRY_SECTIONS = [
    {"key": "basics", "title": "Contact", "kind": "object",
     "fields": BASICS + [{**F("name_bn", "Name in Bangla", placeholder="আয়েশা রহমান", max_len=120,
                              tip="Shown under your name on the Bangladesh template."), "templates": ["bd"]}]},
    {"key": "summary", "path": "basics.summary", "title": "Summary", "kind": "text",
     "field": F("summary", "Summary", "textarea", wide=True, max_len=1500,
                placeholder="Data analyst with 3 years of experience turning sales data into dashboards managers use.",
                tip="Two or three lines: who you are, what you're good at, what you want next.")},
    {"key": "experience", "title": "Experience", "kind": "list", "item": "job",
     "fields": [F("role", "Job title"), F("company", "Employer"), F("location", "City"),
                F("start", "Start", placeholder="Mar 2023", max_len=40),
                F("end", "End", placeholder="Present", max_len=40),
                F("bullets", "Bullets", "lines", wide=True,
                  tip="Start with a verb, add a number if you have one: what you did and what changed.")],
     "examples": [
         "Built a weekly sales dashboard used by 40 managers, replacing 6 Excel reports.",
         "Cut month-end reporting from 3 days to 4 hours by automating data cleaning.",
         "Trained 5 new team members on the order system.",
     ]},
    {"key": "projects", "title": "Projects", "kind": "list", "item": "project",
     "fields": [F("name", "Project name"), F("link", "Link or note", max_len=300),
                F("bullets", "Bullets", "lines", wide=True)],
     "examples": ["Built a Python tool that tracks Dhaka's air quality from public data; 1,200 monthly users."]},
    {"key": "education", "title": "Education", "kind": "list", "item": "degree",
     "fields": [F("degree", "Degree", placeholder="B.Sc. in Statistics"), F("school", "School or university"),
                F("location", "City"), F("start", "Start", max_len=40), F("end", "End", max_len=40),
                F("details", "Details", wide=True, placeholder="CGPA 3.62 / 4.00")]},
    {"key": "skills", "title": "Skills", "kind": "list", "item": "skill group",
     "fields": [F("group", "Group", placeholder="Analysis", max_len=80),
                F("items", "Skills", "csv", wide=True, placeholder="SQL, Python, Power BI",
                  tip="Separate with commas.")]},
    {"key": "languages", "title": "Languages", "kind": "strings", "item": "language",
     "field": F("languages", "Languages", "lines", placeholder="Bangla (native)")},
    {"key": "personal", "title": "Personal details", "kind": "pairs", "templates": ["bd"],
     "field": F("personal", "Personal details", "pairs",
                tip="Common on Bangladeshi CVs. Add only what you're comfortable sharing.")},
]

ACADEMIC_SECTIONS = [
    {"key": "basics", "title": "Contact", "kind": "object",
     "fields": BASICS + [F("pub_name", "Your name in author lists", placeholder="Jahan, N.", max_len=120,
                           tip="We bold it in every publication.")]},
    {"key": "research_interests", "title": "Research interests", "kind": "strings", "item": "interest",
     "field": F("research_interests", "Research interests", "lines", placeholder="Causal machine learning")},
    {"key": "education", "title": "Education", "kind": "list", "item": "degree",
     "fields": [F("degree", "Degree", placeholder="Ph.D. in Computer Science"), F("school", "University"),
                F("location", "City"), F("start", "Start", max_len=40), F("end", "End", max_len=40),
                F("details", "Details", "textarea", wide=True, placeholder="Dissertation title. Advisor.")]},
    {"key": "appointments", "title": "Appointments", "kind": "list", "item": "appointment",
     "fields": [F("role", "Position"), F("org", "Institution"), F("start", "Start", max_len=40),
                F("end", "End", max_len=40)]},
    {"key": "publications", "title": "Publications", "kind": "list", "item": "publication", "max": MAX_PUBLICATIONS,
     "fields": [F("kind", "Type", "select", options=[["journal", "Journal article"], ["conference", "Conference paper"],
                                                     ["preprint", "Preprint"], ["chapter", "Book chapter"],
                                                     ["thesis", "Thesis"], ["other", "Other"]]),
                F("year", "Year", max_len=20), F("title", "Title", wide=True, max_len=600),
                F("authors", "Authors", "authors", wide=True, tip="One per line, as printed: Jahan, N."),
                F("venue", "Journal, conference or book", wide=True, max_len=400,
                  tip="For a thesis, write Doctoral dissertation or Master's thesis."),
                F("volume", "Volume", max_len=40), F("issue", "Issue", max_len=40), F("pages", "Pages", max_len=40),
                F("publisher", "Publisher or university", max_len=200),
                F("doi", "DOI", placeholder="10.1234/abcd", max_len=200)]},
    {"key": "presentations", "title": "Presentations", "kind": "list", "item": "talk",
     "fields": [F("title", "Title", wide=True), F("where", "Where"), F("year", "Year", max_len=20)]},
    {"key": "grants", "title": "Grants and funding", "kind": "list", "item": "grant",
     "fields": [F("title", "Title", wide=True), F("funder", "Funder"), F("role", "Your role"),
                F("amount", "Amount", max_len=60), F("years", "Years", max_len=40)]},
    {"key": "teaching", "title": "Teaching", "kind": "list", "item": "course",
     "fields": [F("course", "Course", wide=True), F("where", "Where"), F("terms", "Terms")]},
    {"key": "awards", "title": "Awards", "kind": "list", "item": "award",
     "fields": [F("title", "Award", wide=True), F("where", "From"), F("year", "Year", max_len=20)]},
    {"key": "service", "title": "Academic service", "kind": "strings", "item": "line",
     "field": F("service", "Service", "lines", placeholder="Reviewer: NeurIPS, ICML")},
    {"key": "skills", "title": "Skills", "kind": "list", "item": "skill group",
     "fields": [F("group", "Group", max_len=80), F("items", "Skills", "csv", wide=True)]},
    {"key": "references", "title": "References", "kind": "list", "item": "referee",
     "fields": [F("name", "Name"), F("title", "Title and institution", wide=True), F("email", "Email", "email")]},
]

SECTIONS = {"industry": INDUSTRY_SECTIONS, "academic": ACADEMIC_SECTIONS}


def editor_schema(doc_type: str) -> dict:
    return {"doc_type": doc_type, "accents": ACCENTS, "sections": SECTIONS[doc_type], "templates": TEMPLATES_BY_TYPE[doc_type]}


def blank_document(doc_type: str) -> dict:
    doc: dict[str, Any] = {"schema_version": SCHEMA_VERSION, "doc_type": doc_type, "lang": "en", "basics": {}}
    for s in SECTIONS[doc_type]:
        if s["key"] not in ("basics", "summary"):
            doc[s["key"]] = []
    return doc


# ---------------------------------------------------------------------------
# Upgrades
# ---------------------------------------------------------------------------

def upgrade(doc: dict) -> dict:
    """Bring an older saved document up to SCHEMA_VERSION.

    Version 0 is any document saved before versions existed (no
    schema_version key): it had "work" instead of "experience" and kept skills
    as one comma-separated string. New versions add a step here.
    """
    doc = copy.deepcopy(doc) if isinstance(doc, dict) else {}
    version = doc.get("schema_version", 0)
    if not isinstance(version, int) or version < 0:
        version = 0
    if version > SCHEMA_VERSION:
        raise ValueError("This document was saved by a newer version of the site. Reload the page.")
    if version < 1:
        if "work" in doc and "experience" not in doc:
            doc["experience"] = doc.pop("work")
        if isinstance(doc.get("skills"), str):
            doc["skills"] = [{"group": "Skills", "items": [x.strip() for x in doc["skills"].split(",") if x.strip()]}]
        doc.setdefault("doc_type", "industry")
        doc["schema_version"] = 1
    return doc


# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------

_SAFE_URL = re.compile(r"^(https?://|mailto:)[^\s<>\"']+$", re.I)
# Characters that Word files, PDFs and UTF-8 can't hold: control codes, half an emoji (a lone surrogate), non-characters.
_CTRL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff\ufffe\uffff]")


def safe_url(value: str) -> str:
    """Only http(s) and mailto links survive; "linkedin.com/in/x" gets https://."""
    v = (value or "").strip()
    if v and not re.match(r"^[a-z][a-z0-9+.-]*:", v, re.I) and "." in v.split("/")[0]:
        v = "https://" + v
    return v if _SAFE_URL.match(v) else ""


def _str(v, max_len=MAX_STR) -> str:
    if v is None:
        return ""
    if not isinstance(v, (str, int, float)):
        return ""
    return _CTRL.sub("", str(v)).strip()[:max_len]


def _strs(v, max_items=MAX_LINES, max_len=MAX_STR) -> list[str]:
    if isinstance(v, str):
        v = [x for x in re.split(r"\n", v)]
    if not isinstance(v, (list, tuple)):
        return []
    out = [_str(x, max_len) for x in v[:max_items]]
    return [x for x in out if x]


def _field(f: dict, v):
    t = f["type"]
    if t in ("text", "email", "textarea"):
        return _str(v, f["max"])
    if t == "url":
        return safe_url(_str(v, f["max"]))
    if t == "select":
        s = _str(v, 40)
        return s if s in [o[0] for o in f["options"]] else f["options"][0][0]
    if t in ("lines", "authors"):
        return _strs(v, MAX_LINES if t == "lines" else 200, f["max"])
    if t == "csv":
        if isinstance(v, str):
            v = v.split(",")
        return _strs(v, 60, 120)
    if t == "pairs":
        out = []
        for item in (v if isinstance(v, (list, tuple)) else [])[:30]:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                a, b = _str(item[0], 80), _str(item[1], 300)
                if a or b:
                    out.append([a, b])
        return out
    if t == "links":
        out = []
        for item in (v if isinstance(v, (list, tuple)) else [])[:8]:
            if isinstance(item, dict):
                url = safe_url(_str(item.get("url"), 300))
                label = _str(item.get("label"), 120) or url.split("://", 1)[-1]
                if url:
                    out.append({"label": label, "url": url})
        return out
    return _str(v, f["max"])


def clean_document(raw: Any) -> dict:
    """Return a safe copy of a posted document: known keys only, sizes capped.

    Raises ValueError with a friendly message when it can't be used at all.
    """
    if not isinstance(raw, dict):
        raise ValueError("The document wasn't readable. Reload the page to restore your last saved copy.")
    doc = upgrade(raw)
    doc_type = doc.get("doc_type") if doc.get("doc_type") in DOC_TYPES else "industry"
    out: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "doc_type": doc_type,
        "lang": doc.get("lang") if doc.get("lang") in LANGS else "en",
    }
    basics_in = doc.get("basics") if isinstance(doc.get("basics"), dict) else {}
    basics: dict[str, Any] = {}
    for s in SECTIONS[doc_type]:
        kind = s["kind"]
        if kind == "object":
            for f in s["fields"]:
                basics[f["key"]] = _field(f, basics_in.get(f["key"]))
        elif kind == "text":
            basics[s["field"]["key"]] = _field(s["field"], basics_in.get(s["field"]["key"]))
        elif kind in ("strings", "pairs"):
            out[s["key"]] = _field(s["field"], doc.get(s["key"]))
        elif kind == "list":
            items = doc.get(s["key"]) if isinstance(doc.get(s["key"]), list) else []
            cleaned = []
            for item in items[: s.get("max", MAX_LIST)]:
                if not isinstance(item, dict):
                    continue
                entry = {f["key"]: _field(f, item.get(f["key"])) for f in s["fields"]}
                if s["key"] == "publications":
                    me = item.get("me")
                    if isinstance(me, int) and not isinstance(me, bool) and 0 <= me < len(entry["authors"]):
                        entry["me"] = me
                if any(entry.values()):
                    cleaned.append(entry)
            out[s["key"]] = cleaned
    out["accent"] = doc.get("accent") if doc.get("accent") in ACCENTS else ""
    if doc_type == "academic":
        out["cite_style"] = doc.get("cite_style") if doc.get("cite_style") in CITE_STYLES else "apa"
    # Bangla name on the Bangladesh template.
    if doc_type == "industry":
        basics["name_bn"] = _str(basics_in.get("name_bn"), 120)
    out["basics"] = basics
    return out
