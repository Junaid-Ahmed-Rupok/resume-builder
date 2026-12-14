"""ORCID (Open Researcher and Contributor ID) import through the free public API.

Public records only, no sign-in. One request lists the works, then one request
per 100 works fetches the details (authors, volume, pages). Results are cached
for ORCID_CACHE_SECONDS so repeat imports don't hit ORCID again.
API docs: https://info.orcid.org/documentation/api-tutorials/ (check the
current rate limits and terms there before launch; they can change).
"""
from __future__ import annotations

import re

import requests
from django.conf import settings
from django.core.cache import cache

from .bibtex import clean_tex, parse_bibtex

API = "https://pub.orcid.org/v3.0"
TIMEOUT = (5, 20)
MAX_WORKS = 300
BULK = 100

KIND_BY_TYPE = {
    "journal-article": "journal", "conference-paper": "conference", "conference-abstract": "conference",
    "conference-poster": "conference", "book-chapter": "chapter", "preprint": "preprint",
    "working-paper": "preprint", "dissertation-thesis": "thesis", "dissertation": "thesis",
}
_ID = re.compile(r"(\d{4})-?(\d{4})-?(\d{4})-?(\d{3}[\dX])", re.I)


class OrcidError(Exception):
    """A message that is safe to show to the person."""


def normalise_orcid(text: str) -> str:
    """Accept "0000-0002-1825-0097" or "https://orcid.org/0000-0002-1825-0097"; check the checksum."""
    m = _ID.search((text or "").strip())
    if not m:
        raise OrcidError("That doesn't look like an ORCID iD. It has 16 characters, like 0000-0002-1825-0097.")
    digits = "".join(m.groups()).upper()
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    if digits[-1] != ("X" if check == 10 else str(check)):
        raise OrcidError("That ORCID iD has a typo: its last character doesn't match. Copy it from your ORCID page.")
    return "-".join(digits[i:i + 4] for i in range(0, 16, 4))


def _get(url: str, session: requests.Session) -> dict:
    try:
        r = session.get(url, headers={"Accept": "application/json",
                                      "User-Agent": f"{getattr(settings, 'SITE_NAME', 'Seamline')}/1.0"},
                        timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise OrcidError("ORCID didn't answer just now. Try again in a minute.") from exc
    if r.status_code == 404:
        raise OrcidError("We couldn't find that ORCID iD. Check it, and that your record is public.")
    if r.status_code == 429:
        raise OrcidError("ORCID is busy right now. Try again in a minute.")
    if r.status_code != 200:
        raise OrcidError("ORCID didn't answer just now. Try again in a minute.")
    return r.json()


def _v(d, *path, default=""):
    for p in path:
        if not isinstance(d, dict):
            return default
        d = d.get(p)
    return d if d is not None else default


def _work_to_publication(work: dict) -> dict | None:
    # Many records carry a BibTeX citation; it has the fullest author list.
    if _v(work, "citation", "citation-type") == "bibtex":
        parsed = parse_bibtex(_v(work, "citation", "citation-value"))
        if parsed.publications:
            pub = parsed.publications[0]
            if work.get("type") in KIND_BY_TYPE:
                pub["kind"] = KIND_BY_TYPE[work["type"]]
            return pub
    title = clean_tex(_v(work, "title", "title", "value"))
    if not title:
        return None
    authors = []
    for c in _v(work, "contributors", "contributor", default=[]) or []:
        name = _v(c, "credit-name", "value")
        if name:
            authors.append(name)
    doi = ""
    for ext in _v(work, "external-ids", "external-id", default=[]) or []:
        if ext.get("external-id-type") == "doi":
            doi = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", ext.get("external-id-value") or "", flags=re.I)
            break
    from .names import split_name

    return {
        "kind": KIND_BY_TYPE.get(work.get("type", ""), "other"),
        "year": str(_v(work, "publication-date", "year", "value")),
        "title": title,
        "authors": [f"{f}, {g}" if g else f for f, g in (split_name(a) for a in authors)],
        "venue": clean_tex(_v(work, "journal-title", "value")),
        "volume": "", "issue": "", "pages": "", "publisher": "",
        "doi": doi if doi.startswith("10.") else "",
    }


def fetch_publications(orcid_text: str, *, session: requests.Session | None = None) -> list[dict]:
    orcid = normalise_orcid(orcid_text)
    key = f"orcid:v1:{orcid}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    session = session or requests.Session()
    summary = _get(f"{API}/{orcid}/works", session)
    codes = []
    for group in summary.get("group") or []:
        ws = group.get("work-summary") or []
        if ws:  # ORCID groups duplicates of one work; take the first (preferred) version.
            codes.append(str(ws[0].get("put-code")))
    codes = codes[:MAX_WORKS]
    pubs: list[dict] = []
    for i in range(0, len(codes), BULK):
        bulk = _get(f"{API}/{orcid}/works/{','.join(codes[i:i + BULK])}", session)
        for item in bulk.get("bulk") or []:
            pub = _work_to_publication(item.get("work") or {})
            if pub:
                pubs.append(pub)
    cache.set(key, pubs, getattr(settings, "ORCID_CACHE_SECONDS", 86400))
    return pubs
