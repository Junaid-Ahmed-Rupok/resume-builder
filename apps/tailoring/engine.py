"""Tailoring engine: the hero feature.

Plain Python, no paid AI, no Django imports (Django only registers extra
dictionary terms from the admin, see apps.py).

Rules that every implementation (rule-based now, a free-tier AI model later)
must keep:
  * Never invent experience, numbers or skills the user did not provide.
  * When a keyword cannot be honestly added to a bullet, the suggestion says
    "Add this only if it's true for you." instead of quietly rewriting it.

Flow: analyze_jd(text) -> JDAnalysis; score_match(analysis, resume) ->
MatchResult; suggest_bullet_edits(match, resume) -> [BulletSuggestion];
apply_suggestion(resume, suggestion) -> new resume dict.
"""
from __future__ import annotations

import copy
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Iterator, Literal

from .skills import Dictionary, Skill, get_dictionary
from .text import Token, normalise, phrase_key, tokenize

Status = Literal["matched", "missing", "weak"]
Importance = Literal["required", "preferred", "normal"]

MAX_JD_CHARS = 20_000          # the view passes settings.TAILOR_MAX_JD_CHARS
MAX_KEYWORDS = 40
NOT_SURE_NOTE = "Add this only if it's true for you."
WORDING_NOTE = "Uses the job post's wording for something you already wrote."
EVIDENCE_NOTE = "This bullet already shows it; this adds the job post's wording."


class JDTooLongError(ValueError):
    def __init__(self, length: int, limit: int):
        super().__init__(f"Job description is {length} characters; the limit is {limit}.")
        self.length, self.limit = length, limit


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Keyword:
    term: str          # canonical form, e.g. "postgresql"
    label: str         # display form, e.g. "PostgreSQL"
    weight: float      # importance from frequency + position in the JD
    category: str = "skill"  # skill | tool | soft | domain | qualification
    importance: Importance = "normal"
    jd_wording: str = ""     # how the job post writes it, e.g. "Postgres"
    count: int = 1
    group: str = ""


@dataclass
class JDAnalysis:
    keywords: list[Keyword]
    title: str | None = None
    company: str | None = None


@dataclass(frozen=True)
class Hit:
    path: str
    start: int
    end: int
    surface: str
    evidence: bool     # True when the field shows use (a bullet), False for a listing (skills, summary)


@dataclass
class KeywordResult:
    keyword: Keyword
    status: Status
    locations: list[str] = field(default_factory=list)  # e.g. ["skills[0].items[1]", "experience[0].bullets[2]"]
    hits: list[Hit] = field(default_factory=list)


@dataclass
class MatchResult:
    score: int  # 0-100
    results: list[KeywordResult]

    def by_status(self, status: Status) -> list[KeywordResult]:
        return [r for r in self.results if r.status == status]


@dataclass
class BulletSuggestion:
    bullet_path: str          # "experience[0].bullets[2]"
    original: str
    suggested: str | None     # None when we can't add the keyword honestly
    keyword: Keyword
    highlight_spans: list[tuple[int, int]] = field(default_factory=list)  # in `suggested`
    note: str | None = None   # e.g. "Add this only if it's true for you."
    kind: str = "add"         # wording | evidence | sibling | add


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

_LIST_WORDS_BEFORE = {"and", "or", "in", "with", "using", "&"}
_LIST_WORDS_AFTER = {"and", "or"}
_LIST_CHARS = set(",/();|:•·")


@dataclass(frozen=True)
class Match:
    term: str
    start: int
    end: int
    surface: str


def _neighbour_char(text: str, i: int, step: int) -> str:
    while 0 <= i < len(text) and text[i] == " ":
        i += step
    return text[i] if 0 <= i < len(text) else ""


def _is_listy(text: str, toks: list[Token], i: int, j: int) -> bool:
    before = _neighbour_char(text, toks[i].start - 1, -1)
    after = _neighbour_char(text, toks[j - 1].end, 1)
    if before in _LIST_CHARS or after in _LIST_CHARS:
        return True
    prev_word = toks[i - 1].text if i > 0 and toks[i - 1].end >= toks[i].start - 2 else ""
    next_word = toks[j].text if j < len(toks) and toks[j].start <= toks[j - 1].end + 2 else ""
    return (prev_word in _LIST_WORDS_BEFORE and before == prev_word[-1:]) or (
        next_word in _LIST_WORDS_AFTER and after == next_word[:1]
    )


def find_matches(text: str, d: Dictionary | None = None) -> list[Match]:
    """All dictionary matches in `text` (already normalised), longest first, no overlaps."""
    d = d or get_dictionary()
    toks = tokenize(text)
    out: list[Match] = []
    i, n = 0, len(toks)
    while i < n:
        found = None
        for length in range(min(d.max_len, n - i), 0, -1):
            j = i + length
            window = toks[i:j]
            raw = tuple(t.raw for t in window)
            low = tuple(t.text for t in window)
            # Skip a window that runs across "&" ("R&D", "P&L") or other glue.
            if length == 1 and _neighbour_char(text, window[0].end, 1) == "&" and window[0].end < len(text) \
                    and text[window[0].end] == "&":
                break
            term = d.cased.get(raw)
            if term:
                skill = d.skills[term]
                if not skill.listy or _is_listy(text, toks, i, j):
                    found = (term, j)
                    break
            term = d.lower.get(low)
            if term and term in d.skills:
                if low in d.context_only and window[0].raw.islower():
                    continue
                found = (term, j)
                break
        if found:
            term, j = found
            s, e = toks[i].start, toks[j - 1].end
            out.append(Match(term, s, e, text[s:e]))
            i = j
        else:
            i += 1
    return out


# ---------------------------------------------------------------------------
# analyze_jd
# ---------------------------------------------------------------------------

_SECTION_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("preferred", re.compile(r"^(nice[- ]to[- ]haves?|preferred( qualifications| skills)?|bonus( points)?|"
                             r"desirable|good to have|plus(es)?|additional (skills|qualifications)|"
                             r"it'?s a plus|extra credit)\b", re.I)),
    ("required", re.compile(r"^(requirements?|required( qualifications| skills)?|qualifications?|must[- ]haves?|"
                            r"what (you'?ll|you will) (need|bring)|what we'?re looking for|who you are|"
                            r"skills( and|&)? (experience|qualifications)?|key skills|essential( skills| criteria)?|"
                            r"educational requirements?|experience requirements?|you have|about you|"
                            r"minimum qualifications|job requirements?)\b", re.I)),
    ("duties", re.compile(r"^(responsibilities|key responsibilities|duties|what (you'?ll|you will) do|"
                          r"the role|role overview|job (description|summary|responsibilities)|your impact|"
                          r"day[- ]to[- ]day)\b", re.I)),
    ("company", re.compile(r"^(about (us|the company|the team|[A-Z][\w&.\- ]{1,40})|who we are|benefits|"
                           r"perks|what we offer|compensation|salary|why join|our values|equal opportunity|"
                           r"how to apply|application process|we offer)\b", re.I)),
]
_SECTION_FACTOR = {"title": 1.6, "required": 1.3, "duties": 1.0, "intro": 1.0, "preferred": 0.6, "company": 0.25}
_PREFERRED_MARKERS = re.compile(r"\b(nice to have|is a plus|a plus|preferred|bonus|an advantage|advantageous|"
                                r"desirable|ideally|good to have|familiarity with)\b", re.I)
_REQUIRED_MARKERS = re.compile(r"\b(must|required|essential|mandatory|strong|proficien\w*|expert\w*|"
                               r"\d+\+? years?)\b", re.I)
_CLAUSE_SPLIT = re.compile(r"(?<=[;.])\s+")
_CATEGORY_FACTOR = {"tool": 1.0, "skill": 1.0, "qualification": 0.8, "domain": 0.7, "soft": 0.6}


def _heading(line: str) -> tuple[str | None, str]:
    """Return (section, rest-of-line) when the line starts a section."""
    clean = line.strip().lstrip("#*•-–— ").strip()
    if not clean:
        return None, ""
    head, sep, rest = clean.partition(":")
    candidate = head if sep else clean
    if len(candidate) > 60:
        return None, line
    for name, pat in _SECTION_PATTERNS:
        if pat.match(candidate.strip()):
            # A heading is short: "Requirements", "About Northwind:", "Requirements: Python, SQL".
            if sep or len(candidate.split()) <= 6:
                return name, rest
    return None, line


_TITLE_PREFIX = re.compile(r"^(job title|position|role|title|vacancy|we'?re hiring|hiring)\s*[:\-–]\s*", re.I)
_COMPANY_LINE = re.compile(r"^(company( name)?|organi[sz]ation|employer)\s*[:\-–]\s*(.+)$", re.I)
_AT_COMPANY = re.compile(r"^(.{3,80}?)\s+(at|@|-|–|—|\|)\s+([A-Z][\w&.,'\- ]{1,60})$")
_HIRING = re.compile(r"^([A-Z][\w&.'\- ]{1,50}?)\s+(?:is|are)\s+(?:hiring|looking for|seeking)\b")
_ABOUT = re.compile(r"^about\s+((?!us\b|the\b|you\b|this\b)[A-Z][\w&.'\- ]{1,40})\s*:?$", re.I)


def _title_and_company(lines: list[str]) -> tuple[str | None, str | None]:
    title = company = None
    for raw in lines:
        line = raw.strip().strip("#*• ").strip()
        if not line:
            continue
        m = _COMPANY_LINE.match(line)
        if m and not company:
            company = m.group(3).strip()
            continue
        m = _TITLE_PREFIX.match(line)
        if m:
            title = title or line[m.end():].strip().rstrip(".")
            continue
        if title is None and len(line) <= 90 and not line.endswith(".") and _heading(line)[0] is None:
            title = line
        if company is None:
            m = _HIRING.match(line) or _ABOUT.match(line)
            if m:
                company = m.group(1).strip()
    if title:
        m = _AT_COMPANY.match(title)
        if m and (m.group(2) in ("at", "@") or company is None
                  or m.group(3).strip().lower() == company.lower()):
            # "Data Analyst at Northwind Retail" beats a later "About Northwind".
            # A dash is weaker: "Registered Nurse - Medical Ward" keeps its ward
            # when the post names the employer elsewhere.
            title, company = m.group(1).strip(), m.group(3).strip()
        elif company is None:
            # A short second line under the title is usually the employer:
            # "English Teacher (IGCSE)" / "Sunbeams School, Dhaka".
            rest = [x.strip() for x in lines if x.strip()]
            if len(rest) > 1 and rest[0].strip("#*• ") == title:
                cand = rest[1].strip("#*• ")
                if len(cand) <= 60 and not cand.endswith((".", ":")) and _heading(cand)[0] is None \
                        and not _HIRING.match(cand):
                    company = cand
    if company:
        company = company.split(",")[0].strip()  # "Apex Garments, Gazipur" -> "Apex Garments"
    return title, company


def analyze_jd(jd_text: str, *, max_chars: int = MAX_JD_CHARS, dictionary: Dictionary | None = None) -> JDAnalysis:
    """Extract weighted keywords from a pasted job description."""
    text = normalise(jd_text)
    if len(text) > max_chars:
        raise JDTooLongError(len(text), max_chars)
    d = dictionary or get_dictionary()
    lines = text.splitlines()
    title, company = _title_and_company(lines)

    factors: dict[str, list[float]] = defaultdict(list)
    imps: dict[str, set[str]] = defaultdict(set)
    surfaces: dict[str, Counter] = defaultdict(Counter)
    section = "intro"
    seen_title = False
    for line in lines:
        if not line.strip():
            continue
        sec, rest = _heading(line)
        if sec:
            section = sec
            if not rest.strip():
                continue
            line = rest
        here = section
        if not seen_title:
            seen_title = True
            if title and title in line:
                here = "title"
        base = _SECTION_FACTOR[here]
        if here == "intro" and _HIRING.match(line.strip()):
            base = 0.4  # "Acme is hiring ... for customer support" describes the company
        base_imp = "required" if here in ("required", "title") else "preferred" if here == "preferred" else "normal"
        company_spans = [(m.start(), m.end()) for m in re.finditer(re.escape(company), line, re.I)] if company else []
        # Markers like "is a plus" apply to their own clause, not the whole line:
        # "Master's degree in Accounting; ACCA part-qualified is a plus."
        for clause in _CLAUSE_SPLIT.split(line):
            if not clause.strip():
                continue
            offset = line.find(clause)
            f, imp = base, base_imp
            if _PREFERRED_MARKERS.search(clause) and here != "title":
                f, imp = min(f, 0.6), "preferred"
            elif _REQUIRED_MARKERS.search(clause) and here not in ("company", "preferred"):
                f, imp = f * 1.2, "required"
            seen_here: set[str] = set()
            for m in find_matches(clause, d):
                s, e = m.start + offset, m.end + offset
                if any(cs <= s and e <= ce for cs, ce in company_spans):
                    continue  # "Brightpath Logistics" is a name, not a skill
                surfaces[m.term][m.surface] += 1
                if m.term in seen_here:
                    continue  # "Excel (pivot tables, VLOOKUP)" counts once
                seen_here.add(m.term)
                factors[m.term].append(f)
                imps[m.term].add(imp)

    keywords: list[Keyword] = []
    for term, fs in factors.items():
        skill: Skill = d.skills[term]
        top = max(fs)
        weight = (top + 0.3 * (sum(fs) - top)) * (1 + 0.15 * math.log2(len(fs)))
        weight *= _CATEGORY_FACTOR.get(skill.category, 1.0)
        if weight < 0.3:  # only seen in the company blurb or benefits
            continue
        kinds = imps[term]
        importance = "required" if "required" in kinds else "normal" if "normal" in kinds else "preferred"
        keywords.append(Keyword(
            term=term, label=skill.label, weight=round(weight, 2), category=skill.category,
            importance=importance, jd_wording=surfaces[term].most_common(1)[0][0], count=len(fs), group=skill.group,
        ))
    keywords.sort(key=lambda k: (-k.weight, k.label.lower()))
    return JDAnalysis(keywords=keywords[:MAX_KEYWORDS], title=title, company=company)


# ---------------------------------------------------------------------------
# Resume walking
# ---------------------------------------------------------------------------

_SKIP_KEYS = {"schema_version", "doc_type", "lang", "email", "phone", "url", "link", "links", "start", "end",
              "date", "year", "doi", "location", "name", "name_bn", "photo", "id", "template", "page_size",
              "personal", "references", "authors", "volume", "pages", "issue"}
# Fields that list or claim a skill without showing its use.
_LISTING_PREFIXES = ("skills", "basics.headline", "basics.summary", "research_interests", "keywords")


@dataclass(frozen=True)
class Field:
    path: str
    text: str
    evidence: bool


def iter_fields(resume: dict) -> Iterator[Field]:
    def walk(node, path: str, key: str | None):
        if isinstance(node, str):
            if node.strip():
                yield Field(path, node, not path.startswith(_LISTING_PREFIXES))
        elif isinstance(node, dict):
            for k, v in node.items():
                if k in _SKIP_KEYS and not (k == "name" and path.startswith("projects")):
                    continue
                yield from walk(v, f"{path}.{k}" if path else k, k)
        elif isinstance(node, (list, tuple)):
            for i, v in enumerate(node):
                yield from walk(v, f"{path}[{i}]", key)

    yield from walk(resume, "", None)


_PATH_RE = re.compile(r"([^.\[\]]+)|\[(\d+)\]")


def _path_parts(path: str) -> list[str | int]:
    return [int(idx) if idx else key for key, idx in _PATH_RE.findall(path)]


def get_path(resume: dict, path: str):
    node = resume
    for part in _path_parts(path):
        node = node[part]
    return node


def set_path(resume: dict, path: str, value) -> None:
    parts = _path_parts(path)
    node = resume
    for part in parts[:-1]:
        node = node[part]
    node[parts[-1]] = value


# ---------------------------------------------------------------------------
# score_match
# ---------------------------------------------------------------------------

_STATUS_VALUE = {"matched": 1.0, "weak": 0.6, "missing": 0.0}


def score_match(analysis: JDAnalysis, resume: dict, *, dictionary: Dictionary | None = None) -> MatchResult:
    """Compare JD keywords with the resume JSON (schema_version 1).

    matched: shown in a bullet, project, education or other evidence field.
    weak:    only listed (skills, headline, summary), with nothing showing use.
    missing: not found.
    """
    d = dictionary or get_dictionary()
    hits: dict[str, list[Hit]] = defaultdict(list)
    for f in iter_fields(resume):
        text = normalise(f.text)
        for m in find_matches(text, d):
            hits[m.term].append(Hit(f.path, m.start, m.end, m.surface, f.evidence))

    from .skills import IMPLIES

    # "Django" in a bullet shows Python: a listed skill counts as shown when a
    # bullet uses a tool that implies it. It never turns "missing" into a match.
    implied: dict[str, list[str]] = defaultdict(list)
    for term, hs in hits.items():
        for h in hs:
            if h.evidence:
                for t in IMPLIES.get(term, ()):
                    implied[t].append(h.path)

    results: list[KeywordResult] = []
    total = got = 0.0
    for kw in analysis.keywords:
        hs = hits.get(kw.term, [])
        status: Status = "matched" if any(h.evidence for h in hs) else "weak" if hs else "missing"
        if status == "weak" and implied.get(kw.term):
            status = "matched"
        locations = list(dict.fromkeys(h.path for h in hs))
        results.append(KeywordResult(kw, status, locations, hs))
        w = kw.weight * (1.25 if kw.importance == "required" else 0.7 if kw.importance == "preferred" else 1.0)
        total += w
        got += w * _STATUS_VALUE[status]
    score = round(100 * got / total) if total else 0
    return MatchResult(score=score, results=results)


# ---------------------------------------------------------------------------
# suggest_bullet_edits
# ---------------------------------------------------------------------------

_BULLET_PATH = re.compile(r"(^|\.)bullets\[\d+\]$|^basics\.summary$|^projects\[\d+\]\.description$")


def _alnum(x: str) -> str:
    return re.sub(r"[^a-z0-9+#]", "", x.lower())


def _same_words(a: str, b: str) -> bool:
    """True when two wordings differ only in case or a plural "s"."""
    def key(x):
        return tuple(t[:-1] if t.endswith("s") and len(t) > 3 else t for t in phrase_key(x))
    return key(a) == key(b)


def _is_spelling_variant(surface: str, kw: Keyword) -> bool:
    """"Postgres" or "NodeJS" for a post that says "PostgreSQL" / "Node.js".

    Only swaps a shortened or differently punctuated spelling for the job post's
    full name. "GitLab" is not a spelling of "Git", and "Excel" is not a
    spelling of "Advanced Excel", so neither is swapped.
    """
    jd, label, mine = _alnum(kw.jd_wording), _alnum(kw.label), _alnum(surface)
    if jd != label or _same_words(surface, kw.jd_wording):
        return False
    return mine == label or (len(mine) >= 4 and label.startswith(mine))


def _display(kw: Keyword) -> str:
    """How to write the keyword inside someone's sentence."""
    if kw.category == "tool" or kw.category == "qualification":
        return kw.label
    label = kw.label
    if len(label) > 1 and label[1].islower() and label.split()[0] not in ("English", "Bangla"):
        return label[0].lower() + label[1:]
    return label


def _stem(text: str) -> tuple[str, str]:
    t = text.rstrip()
    end = ""
    while t and t[-1] in ".;":
        end = "."
        t = t[:-1].rstrip()
    return t, end or "."


def _evidence_at(text: str, stems: tuple[str, ...]) -> int | None:
    low = text.lower()
    for stem in stems:
        m = re.search(r"(?<![a-z])" + re.escape(stem.lower()), low)
        if m:
            return m.start()
    return None


def _append(original: str, kw: Keyword) -> tuple[str, tuple[int, int]]:
    stem, end = _stem(original)
    words = _display(kw)
    prefix = f"{stem}, using " if kw.category == "tool" else f"{stem} ("
    close = "" if kw.category == "tool" else ")"
    return f"{prefix}{words}{close}{end}", (len(prefix), len(prefix) + len(words))


def _insert_after(original: str, at: int, words: str, *, bracket: bool) -> tuple[str, tuple[int, int]]:
    rest = original[at:]
    if bracket:
        glue, close = " (", ")"
    elif re.match(r"\s+(and|or)\s", rest) or rest.startswith(","):
        glue, close = ", ", ""          # "with Django, Celery and Postgres"
    else:
        glue, close = " and ", ""       # "on GitLab and GitHub Actions"
    out = original[:at] + glue + words + close + rest
    start = at + len(glue)
    return out, (start, start + len(words))


def _after_match(text: str, m: Match) -> int:
    """End of a match, keeping a bracket that belongs to it: "Python (pandas)"."""
    at = m.end
    tail = re.match(r"\s*\([^)]{1,40}\)", text[at:])
    return at + tail.end() if tail else at


def suggest_bullet_edits(match: MatchResult, resume: dict, *, max_per_bullet: int = 1,
                         max_total: int = 8, dictionary: Dictionary | None = None) -> list[BulletSuggestion]:
    """The single hook for suggestion generation.

    v1: rule-based templates using the user's own wording.
    Later: may call a free-tier AI model whose terms allow commercial use, with
    the same output type and the same never-invent-facts rule.

    Kinds, from most to least certain:
      wording:  the resume spells a tool differently ("Postgres"); use the job post's name.
      evidence: a bullet already shows it, by a word ("dashboard") or a tool that implies
                it ("Django" shows Python); name it there.
      sibling:  a bullet uses a related tool (Power BI for Tableau); add it there only if true.
      add:      nothing to attach it to; say so and let the person decide.
    Matched keywords only ever get "wording" suggestions.
    """
    from .skills import IMPLIES

    d = dictionary or get_dictionary()
    bullets = [f for f in iter_fields(resume) if f.evidence and _BULLET_PATH.search(f.path)]
    summary = (resume.get("basics") or {}).get("summary")
    if summary:
        bullets.append(Field("basics.summary", summary, False))
    texts = {b.path: normalise(b.text) for b in bullets}
    matches = {b.path: find_matches(texts[b.path], d) for b in bullets}

    used: Counter = Counter()
    out: list[BulletSuggestion] = []

    def free(path: str) -> bool:
        return used[path] < max_per_bullet

    # Matched keywords first: their only suggestion is a safe spelling fix, and it
    # should get its bullet before a less certain suggestion takes it.
    ordered = sorted(match.results, key=lambda r: (r.status != "matched", -r.keyword.weight, r.keyword.label.lower()))
    for r in ordered:
        if len(out) >= max_total:
            break
        kw = r.keyword
        skill = d.skills.get(kw.term)
        if skill is None:
            continue
        sug: BulletSuggestion | None = None

        # 1. Same tool, other spelling.
        if kw.category == "tool":
            for h in r.hits:
                if free(h.path) and _is_spelling_variant(h.surface, kw):
                    original = normalise(get_path(resume, h.path))
                    new = original[:h.start] + kw.jd_wording + original[h.end:]
                    sug = BulletSuggestion(h.path, original, new, kw, [(h.start, h.start + len(kw.jd_wording))],
                                           WORDING_NOTE, "wording")
                    break
        if r.status == "matched":
            if sug:
                used[sug.bullet_path] += 1
                out.append(sug)
            continue

        if sug is None and kw.category == "qualification":
            if r.status == "missing":
                sug = BulletSuggestion("education", "", None, kw, [], NOT_SURE_NOTE, "add")
            else:
                continue  # listed is enough for a certificate or degree

        # 2a. A tool in a bullet implies it: "Django" -> "Django (Python)".
        if sug is None:
            for b in bullets:
                if not free(b.path) or b.path == "basics.summary":
                    continue
                for m in matches[b.path]:
                    if kw.term in IMPLIES.get(m.term, ()):
                        new, span = _insert_after(texts[b.path], _after_match(texts[b.path], m), _display(kw),
                                                  bracket=True)
                        sug = BulletSuggestion(b.path, texts[b.path], new, kw, [span], EVIDENCE_NOTE, "evidence")
                        break
                if sug:
                    break

        # 2b. A word in a bullet shows it: "dashboard" -> "(data visualization)".
        if sug is None and skill.evidence:
            for b in bullets:
                if free(b.path) and _evidence_at(texts[b.path], skill.evidence) is not None:
                    new, span = _append(texts[b.path], kw)
                    sug = BulletSuggestion(b.path, texts[b.path], new, kw, [span], EVIDENCE_NOTE, "evidence")
                    break

        # 3. A related tool in a bullet: suggest it alongside, only if true.
        if sug is None and kw.category == "tool":
            for b in bullets:
                if not free(b.path) or b.path == "basics.summary":
                    continue
                # The last related tool reads best: "on GitLab and GitHub Actions".
                for m in reversed(matches[b.path]):
                    sib = d.skills.get(m.term)
                    if not sib or sib.term == skill.term or sib.group != skill.group:
                        continue
                    # Siblings are near-substitutes: two BI tools, two databases. SQL
                    # counts as a sibling of a database ("SQL (PostgreSQL)").
                    if not (sib.category == "tool" or (sib.category == "skill" and sib.group == "db")):
                        continue
                    new, span = _insert_after(texts[b.path], _after_match(texts[b.path], m), _display(kw),
                                              bracket=sib.category == "skill")
                    sug = BulletSuggestion(b.path, texts[b.path], new, kw, [span], NOT_SURE_NOTE, "sibling")
                    break
                if sug:
                    break

        # 4. Nowhere honest to put it.
        if sug is None:
            target = "skills" if kw.category in ("tool", "skill") else "experience"
            sug = BulletSuggestion(target, "", None, kw, [], NOT_SURE_NOTE, "add")

        if sug.suggested is not None:
            used[sug.bullet_path] += 1
        out.append(sug)
    out.sort(key=lambda x: (x.suggested is None, -x.keyword.weight, x.keyword.label.lower()))
    return out


def apply_suggestion(resume: dict, suggestion: BulletSuggestion, text: str | None = None) -> dict:
    """Return a copy of the resume with the suggestion (or the person's edit of it) applied."""
    new_text = text if text is not None else suggestion.suggested
    if new_text is None:
        raise ValueError("This suggestion has no text to apply.")
    out = copy.deepcopy(resume)
    set_path(out, suggestion.bullet_path, new_text)
    return out
