"""BibTeX -> our publication dicts (the same shape the editor uses).

Uses bibtexparser 1.x for the grammar, then our own clean-up for LaTeX accents,
braces and entry types. Never raises on bad input: returns warnings instead.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import bibtexparser
from bibtexparser.bparser import BibTexParser
from bibtexparser.latexenc import latex_to_unicode

from .names import split_name

MAX_BIBTEX_BYTES = 200_000
MAX_ENTRIES = 300

KIND_BY_TYPE = {
    "article": "journal", "inproceedings": "conference", "conference": "conference", "proceedings": "conference",
    "incollection": "chapter", "inbook": "chapter", "book": "other", "phdthesis": "thesis",
    "mastersthesis": "thesis", "thesis": "thesis", "unpublished": "preprint", "techreport": "other",
    "misc": "other", "online": "other",
}
THESIS_TYPE = {"phdthesis": "Doctoral dissertation", "mastersthesis": "Master's thesis"}
_PREPRINT_VENUES = re.compile(r"\b(arxiv|biorxiv|medrxiv|ssrn|psyarxiv|osf preprints|research square)\b", re.I)


@dataclass
class ImportResult:
    publications: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def clean_tex(value: str) -> str:
    """LaTeX -> plain Unicode text: accents, \\&, --, ~, braces, $math$ markers, extra spaces."""
    if not value:
        return ""
    s = value
    s = re.sub(r"\\(textbf|textit|emph|textrm|textsc|mathrm|mbox|url)\s*\{", "{", s)
    try:
        s = latex_to_unicode(s)
    except Exception:  # noqa: BLE001 - keep the raw text rather than fail the import
        pass
    s = s.replace("---", "—").replace("--", "–").replace("~", " ").replace("\\&", "&").replace("\\%", "%")
    s = s.replace("\\_", "_").replace("\\#", "#").replace("\\$", "$")
    s = re.sub(r"(?<!\\)\$", "", s)
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    return " ".join(s.split())


def _authors(raw: str) -> list[str]:
    raw = clean_tex(raw)
    if not raw:
        return []
    out = []
    for part in re.split(r"\s+and\s+", raw, flags=re.I):
        part = part.strip()
        if not part:
            continue
        if part.lower() == "others":
            out.append("others")
            continue
        family, given = split_name(part)
        out.append(f"{family}, {given}" if given else family)
    return out


def _doi(entry: dict) -> str:
    doi = clean_tex(entry.get("doi", ""))
    doi = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", doi, flags=re.I).strip()
    if not doi:
        eprint = clean_tex(entry.get("eprint", ""))
        prefix = clean_tex(entry.get("archiveprefix", entry.get("eprinttype", ""))).lower()
        if eprint and (prefix == "arxiv" or re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", eprint)):
            doi = f"10.48550/arXiv.{re.sub(r'v\d+$', '', eprint)}"
    return doi if doi.startswith("10.") else ""


def _year(entry: dict) -> str:
    y = clean_tex(entry.get("year", ""))
    if not y and entry.get("date"):
        y = clean_tex(entry["date"])[:4]
    m = re.search(r"\b(1[89]\d\d|20\d\d|21\d\d)\b", y)
    return m.group(1) if m else ""


def entry_to_publication(entry: dict) -> dict:
    etype = entry.get("ENTRYTYPE", "misc").lower()
    kind = KIND_BY_TYPE.get(etype, "other")
    venue = ""
    publisher = clean_tex(entry.get("publisher", ""))
    if etype == "article":
        venue = clean_tex(entry.get("journal", entry.get("journaltitle", "")))
    elif etype in ("inproceedings", "conference", "incollection", "inbook"):
        venue = clean_tex(entry.get("booktitle", ""))
    elif kind == "thesis":
        venue = THESIS_TYPE.get(etype) or clean_tex(entry.get("type", "")) or "Thesis"
        publisher = clean_tex(entry.get("school", entry.get("institution", "")))
    else:
        venue = clean_tex(entry.get("journal", entry.get("howpublished", entry.get("booktitle", ""))))
    archive = clean_tex(entry.get("archiveprefix", entry.get("eprinttype", "")))
    if kind in ("journal", "other") and (_PREPRINT_VENUES.search(venue) or archive.lower() == "arxiv"):
        kind = "preprint"
        venue = venue if _PREPRINT_VENUES.search(venue) else "arXiv"
        if venue.lower().startswith("arxiv"):
            venue = "arXiv"
    if etype == "unpublished" and not venue:
        venue = clean_tex(entry.get("note", ""))
    return {
        "kind": kind,
        "year": _year(entry),
        "title": clean_tex(entry.get("title", "")).rstrip("."),
        "authors": _authors(entry.get("author", "")) or _authors(entry.get("editor", "")),
        "venue": venue,
        "volume": clean_tex(entry.get("volume", "")),
        "issue": clean_tex(entry.get("number", entry.get("issue", ""))),
        "pages": clean_tex(entry.get("pages", "")).replace("-", "–").replace("––", "–"),
        "publisher": publisher,
        "doi": _doi(entry),
    }


def parse_bibtex(text: str) -> ImportResult:
    result = ImportResult()
    if not text or not text.strip():
        result.warnings.append("Paste at least one BibTeX entry, starting with @article{ or similar.")
        return result
    if len(text.encode("utf-8")) > MAX_BIBTEX_BYTES:
        result.warnings.append("That's more BibTeX than we can read at once (200 KB). Import it in parts.")
        return result
    parser = BibTexParser(common_strings=True)
    parser.ignore_nonstandard_types = False
    parser.homogenise_fields = True
    try:
        db = bibtexparser.loads(text, parser=parser)
    except Exception:  # noqa: BLE001
        result.warnings.append("We couldn't read that BibTeX. Check that each entry starts with @ and its braces match.")
        return result
    entries = db.entries[:MAX_ENTRIES]
    if len(db.entries) > MAX_ENTRIES:
        result.warnings.append(f"We imported the first {MAX_ENTRIES} entries.")
    if not entries:
        result.warnings.append("We didn't find any entries. Each one should start like @article{key, ...}.")
    for entry in entries:
        pub = entry_to_publication(entry)
        if not pub["title"]:
            result.warnings.append(f"Skipped an entry with no title ({entry.get('ID', 'no key')}).")
            continue
        if not pub["year"]:
            result.warnings.append(f"“{pub['title'][:60]}” has no year; it shows as n.d.")
        result.publications.append(pub)
    return result


def dedupe(existing: list[dict], new: list[dict]) -> tuple[list[dict], int]:
    """Drop new items already present (same DOI, or same title ignoring case and punctuation)."""
    def key(p):
        return (p.get("doi") or "").lower() or re.sub(r"\W+", "", (p.get("title") or "").lower())

    seen = {key(p) for p in existing}
    out, skipped = [], 0
    for p in new:
        k = key(p)
        if k in seen:
            skipped += 1
            continue
        seen.add(k)
        out.append(p)
    return out, skipped
