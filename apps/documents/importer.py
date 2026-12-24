"""Turn an old resume (PDF, Word or pasted text) into an editor document.

Plain rules, no AI service: nothing leaves our server and nothing is stored. The rules look
for section headings, dates and bullets. Whatever we can't place is handed back as
`leftover`, so the person sees it instead of losing it.
"""
from __future__ import annotations

import io
import re
import zipfile

from .schema import safe_url

MAX_CHARS = 40_000
MAX_PAGES = 10
MAX_UNZIPPED = 40_000_000


class CannotRead(Exception):
    """Shown to the person as it is."""


# ---------------------------------------------------------------------------
# Files -> text
# ---------------------------------------------------------------------------

def read_file(name: str, data: bytes) -> str:
    if data.startswith(b"%PDF"):
        text = _pdf_text(data)
        if len(text.strip()) < 40:
            raise CannotRead("This PDF holds a picture of your resume, not text, so we can't read it. "
                             "Type or paste the text instead.")
        return text
    if data.startswith(b"PK"):
        return _docx_text(data)
    if name.lower().endswith((".txt", ".md")):
        return data.decode("utf-8", "replace")
    raise CannotRead("We can read PDF, Word (.docx) and text files. For anything else, copy the text and paste it.")


def _pdf_text(data: bytes) -> str:
    """The text as a person reads it: row by row, or column by column when the page has a side panel."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LAParams, LTTextContainer, LTTextLine
    from pdfminer.pdfdocument import PDFPasswordIncorrect

    out, size = [], 0
    try:
        for page in extract_pages(io.BytesIO(data), maxpages=MAX_PAGES, laparams=LAParams(char_margin=1.6, boxes_flow=None)):
            lines = []
            for box in page:
                if isinstance(box, LTTextContainer):
                    for ln in box:
                        if isinstance(ln, LTTextLine) and ln.get_text().strip():
                            lines.append((ln.x0, ln.x1, (ln.y0 + ln.y1) / 2, ln.height, ln.get_text().strip()))
            for column in _columns(lines, page.width, page.height):
                out += _rows(column)
            size = sum(map(len, out))
            if size > MAX_CHARS:
                break
    except PDFPasswordIncorrect as exc:
        raise CannotRead("This PDF is locked with a password. Save a copy without it, or paste the text.") from exc
    except Exception as exc:  # noqa: BLE001 - damaged files fail in many ways
        raise CannotRead("We couldn't open this PDF. Copy the text out of it and paste it instead.") from exc
    return "\n".join(out)


def _columns(lines, width, height):
    """[lines], or [wide part, side panel] when nothing below the page's header crosses a gutter."""
    body = [ln for ln in lines if ln[2] < height * 0.84]
    best = None
    for pct in range(24, 73, 2):
        x = width * pct / 100
        left, right = [b for b in body if b[1] <= x], [b for b in body if b[0] >= x]
        crossing = len(body) - len(left) - len(right)
        if crossing <= 1 and min(len(left), len(right)) >= 6 and any(_heading_key(b[4]) for b in left) and any(
                _heading_key(b[4]) for b in right):
            best = min(best or (99, 0), (crossing, x))
    if not best:
        return [lines]
    x = best[1]
    left, right = [b for b in lines if (b[0] + b[1]) / 2 <= x], [b for b in lines if (b[0] + b[1]) / 2 > x]
    has_name = sum(len(b[4]) for b in left) < sum(len(b[4]) for b in right)
    return [right, left] if has_name else [left, right]


def _rows(lines) -> list[str]:
    """Pieces on the same height make one line, with a tab where there's a gap (a right-aligned date, say)."""
    rows: list[list] = []
    for ln in sorted(lines, key=lambda b: -b[2]):
        if rows and abs(rows[-1][0][2] - ln[2]) < max(3.0, 0.45 * min(ln[3], rows[-1][0][3])):
            rows[-1].append(ln)
        else:
            rows.append([ln])
    out = []
    for row in rows:
        row.sort()
        text = row[0][4]
        for prev, ln in zip(row, row[1:]):
            text += (" " if BULLET.fullmatch(prev[4]) or ln[0] - prev[1] < 0.6 * ln[3] else "\t") + ln[4]
        out.append(text)
    return out


def _docx_text(data: bytes) -> str:
    from docx import Document as Docx
    from docx.table import Table

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                raise CannotRead("This Word file is too big. Copy the text and paste it instead.")
        doc = Docx(io.BytesIO(data))
        out = []
        for block in doc.iter_inner_content():
            if isinstance(block, Table):
                for row in block.rows:
                    cells = []
                    for c in row.cells:
                        if c.text.strip() and c.text not in cells:  # merged cells repeat themselves
                            cells.append(c.text)
                    out.append("\t".join(cells) if all("\n" not in c for c in cells) else "\n".join(cells))
            else:
                style = (block.style.name if block.style is not None else "").lower()
                is_item = "bullet" in style or "list" in style or block._p.find(".//{*}numPr") is not None
                out.append(("• " if is_item and block.text.strip() else "") + block.text)
        return "\n".join(out)
    except CannotRead:
        raise
    except Exception as exc:  # noqa: BLE001 - damaged or non-Word zip files
        raise CannotRead("We couldn't open this Word file. Save it as .docx again, or paste the text.") from exc


# ---------------------------------------------------------------------------
# Text -> document
# ---------------------------------------------------------------------------

HEADINGS = {
    "summary": "summary|profile|about|about me|professional summary|career summary|executive summary|personal profile|"
               "career objective|objective|professional profile|personal statement|সারসংক্ষেপ|ক্যারিয়ারের লক্ষ্য|প্রোফাইল|পরিচিতি",
    "experience": "experience|work experience|professional experience|employment|employment history|work history|"
                  "career history|relevant experience|experiences|internship|internships|অভিজ্ঞতা|পেশাগত অভিজ্ঞতা|কর্মজীবন",
    "projects": "projects|personal projects|academic projects|selected projects|key projects|project|প্রকল্প",
    "education": "education|academic qualification|academic qualifications|educational qualification|"
                 "educational qualifications|academic background|education and training|qualifications|শিক্ষা|শিক্ষাগত যোগ্যতা",
    "skills": "skills|technical skills|key skills|core skills|core competencies|skills and tools|skills & tools|"
              "professional skills|areas of expertise|expertise|technologies|skill|দক্ষতা",
    "languages": "languages|language|language proficiency|language skills|ভাষা",
    "personal": "personal details|personal information|personal info|ব্যক্তিগত তথ্য",
    "contact": "contact|contact details|contact information|contact info|যোগাযোগ",
    "other": "references|reference|certifications|certificates|certification|awards|achievements|honors|honours|"
             "awards and honors|publications|interests|hobbies|volunteering|volunteer experience|training|trainings|"
             "extracurricular activities|activities|declaration|courses|রেফারেন্স",
}
_HEADING = {h: key for key, names in HEADINGS.items() for h in names.split("|")}
_SQUEEZED = {h.replace(" ", ""): key for h, key in _HEADING.items()}
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?"
_POINT = rf"(?:{_MONTH}\s*,?\s*(?:19|20)\d\d|(?:0?[1-9]|1[0-2])[/.](?:19|20)\d\d|(?:19|20)\d\d)"
_END = rf"(?:{_POINT}|present|current|now|ongoing|today|till date|to date|continuing)"
RANGE = re.compile(rf"\(?\b({_POINT})\s*(?:-|–|—|−|to|until)\s*({_END})\b\)?", re.I)
POINT = re.compile(rf"\(?\b({_POINT})\b\)?", re.I)
BULLET = re.compile(r"^\s*(?:[•●▪■◦‣∙·○◆➢➤✓✔❖\uf0b7\uf0a7]|[-–*](?=\s)|o(?=\s+[A-Z]))\s*")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w/])\+?\(?\d[\d\s().-]{7,17}\d(?!\w)")
LINK = re.compile(r"(?:https?://)?(?:www\.)?(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|me|app|bd|edu|co|ai|info|site)(?:/[^\s|,;•·]*)?", re.I)
ROLE = re.compile(r"\b(engineer|developer|analyst|manager|officer|intern|internee|trainee|assistant|associate|teacher|"
                  r"lecturer|tutor|instructor|executive|nurse|accountant|designer|consultant|director|specialist|"
                  r"coordinator|supervisor|lead|head|administrator|researcher|scientist|architect|representative|writer|"
                  r"editor|cashier|driver|technician|doctor|pharmacist|founder|freelancer|volunteer|president|secretary|"
                  r"programmer|tester|recruiter|auditor|clerk|agent|operator|chef|professor|fellow|merchandiser)\b", re.I)
DEGREE = re.compile(r"\b(b\.?\s?sc|m\.?\s?sc|b\.?\s?a|m\.?\s?a|b\.?\s?b\.?\s?a|m\.?\s?b\.?\s?a|b\.?\s?com|m\.?\s?com|"
                    r"b\.?\s?tech|m\.?\s?tech|b\.?\s?s|m\.?\s?s|b\.?\s?eng|m\.?\s?eng|ph\.?\s?d|mbbs|ll\.?b|hsc|ssc|"
                    r"h\.s\.c|s\.s\.c|a[- ]levels?|o[- ]levels?|bachelor\S*|master\S*|diploma|doctor\S*|associate|"
                    r"higher secondary|secondary school certificate|dakhil|alim|certificate)\b", re.I)
SCHOOL = re.compile(r"\b(university|college|school|institute|academy|polytechnic|madrasah?|board|faculty|buet|ruet|"
                    r"kuet|cuet|iut|nsu|brac)\b", re.I)
ABBREV = re.compile(r"\b(?:ltd|inc|co|corp|pvt|llc|plc|dept)\.\s*$", re.I)
GRADE = re.compile(r"\b(?:c?gpa|grade|result|marks|percentage|division|class)\b", re.I)


def _heading_key(line: str) -> str | None:
    text = line.strip().strip(":：-–—_=• ").lower()
    if text.count(" ") >= 3 and text.replace(" ", "") in _SQUEEZED:  # letter-spaced: "E D U CAT I O N"
        return _SQUEEZED[text.replace(" ", "")]
    return _HEADING.get(re.sub(r"\s+", " ", text)) if len(text) <= 40 else None


def _lines(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.replace("\r", "\n").replace("\u00a0", " ").replace("\u200b", "").split("\n"):
        line = re.sub(r"[ \u2000-\u200a]+", " ", raw).strip(" ")
        if not line.strip() or re.fullmatch(r"(?:page )?\d+(?: of \d+)?|made with .{1,40}", line.strip(), re.I):
            continue
        if out and BULLET.fullmatch(out[-1]):  # a bullet mark on a line of its own
            out[-1] = "• " + line.strip()
        else:
            out.append(line)
    return out


def _is_bullet(line: str) -> bool:
    return bool(BULLET.match(line))


def _unbullet(line: str) -> str:
    return BULLET.sub("", line, count=1).strip()


def _split_parts(text: str) -> list[str]:
    parts = re.split(r"\s*[·•]\s+|\s*[|\t]\s*|\s+[-–—]\s+|\s+at\s+|\s+@\s+", text)
    return [p.strip(" ,;·|–—-()") for p in parts if p.strip(" ,;·|–—-()")]


def _take_dates(text: str, single: bool) -> tuple[str, str, str]:
    m = RANGE.search(text)
    if m:
        return text[: m.start()] + "\t" + text[m.end():], m.group(1).strip(), m.group(2).strip()
    if single:
        m = POINT.search(text)
        if m:
            return text[: m.start()] + "\t" + text[m.end():], "", m.group(1).strip()
    return text, "", ""


def _looks_like_title(line: str) -> bool:
    return (not _is_bullet(line) and len(line) <= 90 and (not line.rstrip().endswith((".", ";", ",")) or ABBREV.search(line))
            and (line[:1].isupper() or line[:1].isdigit() or not line[:1].isascii()))


def _entries(lines: list[str], *, single: bool) -> list[dict]:
    """Group a section's lines into entries. An entry starts at the line that holds its dates."""
    def dated(i):
        if _is_bullet(lines[i]) or len(lines[i]) > 150:
            return False
        return bool(RANGE.search(lines[i]) or (single and POINT.search(lines[i]) and not GRADE.match(lines[i])))

    marked = any(_is_bullet(x) for x in lines)
    heads: list[tuple[int, int]] = []
    last = 0  # first line not yet used by an entry's header
    for i in range(len(lines)):
        if i < last or not dated(i):
            continue
        start, end = i, i + 1
        rest = _split_parts(_take_dates(lines[i], single)[0])
        # Title lines above the dates belong to this entry, if the entry before has clearly ended.
        back = 2 if not rest else 1
        while (back and start - 1 >= last and _looks_like_title(lines[start - 1])
               and len(rest) < 2 and not GRADE.match(lines[start - 1])
               and (start - 1 == last or lines[start - 2].rstrip().endswith((".", ")")) or _is_bullet(lines[start - 2])
                    or (marked and len(lines[start - 1]) <= 60)
                    or (start - 2 >= last and _looks_like_title(lines[start - 2])))):
            start -= 1
            back -= 1
        # And one short line below, when it's followed by bullets or the header is still thin.
        known = len(rest) + (i - start)
        if (end < len(lines) and known < 2 and _looks_like_title(lines[end]) and not dated(end)
                and not GRADE.match(lines[end]) and len(lines[end]) <= 70):
            end += 1
        heads.append((start, end))
        last = end
    if not heads:
        return []
    out = []
    for n, (start, end) in enumerate(heads):
        stop = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        out.append({"head": lines[start:end], "body": lines[end:stop]})
    out[0]["before"] = lines[: heads[0][0]]
    return out


def _bullets(lines: list[str]) -> list[str]:
    marked = any(_is_bullet(x) for x in lines)
    out: list[str] = []
    for line in lines:
        if _is_bullet(line):
            out.append(_unbullet(line))
        elif out and (marked or line[:1].islower() or not out[-1].endswith((".", "!", ";"))):
            out[-1] = (out[-1] + ("" if out[-1].endswith("-") else " ") + line).strip()  # a wrapped line
        else:
            out.append(line.strip())
    return [b for b in out if b]


def _place(parts: list[str], first: re.Pattern, second: re.Pattern | None) -> tuple[str, str, list[str]]:
    """Which part is the role (or degree), which the employer (or school)."""
    parts = list(parts)
    a = next((p for p in parts if first.search(p) and not (second and second.search(p) and not first.match(p))), None)
    if a is None and second:
        b = next((p for p in parts if second.search(p)), None)
        a = next((p for p in parts if p != b), "")
    elif a is None:
        a = parts[0] if parts else ""
    if a in parts:
        parts.remove(a)
    b = next((p for p in parts if second and second.search(p)), parts[0] if parts else "")
    if b in parts:
        parts.remove(b)
    return a, b, parts


def _experience(lines):
    jobs, left = [], []
    for e in _entries(lines, single=False):
        left += e.get("before", [])
        parts, start, end = [], "", ""
        for h in e["head"]:
            text, s, t = _take_dates(h, False)
            start, end = start or s, end or t
            parts += _split_parts(text)
        if len(parts) == 1 and ", " in parts[0]:
            parts = [x.strip() for x in parts[0].split(", ", 1)]
        role, company, rest = _place(parts, ROLE, None)
        if m := re.match(r"([^,]+), (.+)$", role):  # "Data Analyst, Northwind Ltd." next to a city
            if ROLE.search(m.group(1)) and not ROLE.search(m.group(2)):
                role, rest, company = m.group(1), [company, *rest] if company else rest, m.group(2)
        location = ", ".join(rest)
        if not location and ", " in company:
            company, location = [x.strip() for x in company.split(", ", 1)]
            if re.match(r"(?:inc|ltd|llc|limited|plc|co|corp)\b\.?", location, re.I):
                company, location = f"{company}, {location}", ""
        jobs.append({"role": role, "company": company, "location": location, "start": start, "end": end,
                     "bullets": _bullets(e["body"])})
    if not jobs and lines:
        jobs = [{"role": "", "company": "", "location": "", "start": "", "end": "", "bullets": _bullets(lines)}]
    return jobs, left


def _education(lines):
    out, left = [], []
    for e in _entries([_unbullet(x) if _is_bullet(x) else x for x in lines], single=True):
        left += e.get("before", [])
        parts, start, end, details = [], "", "", []
        for h in e["head"]:
            text, s, t = _take_dates(h, True)
            start, end = start or s, end or t
            parts += _split_parts(text)
        for line in e["body"]:
            (parts if len(parts) < 2 and not GRADE.search(line) and len(line) < 80 else details).append(line.strip())
        flat = []
        for p in parts:  # "B.Sc. in Statistics, University of Dhaka"
            m = re.search(r",\s+(?=[^,]*" + SCHOOL.pattern + ")", p, re.I)
            flat += [p[: m.start()], p[m.end():]] if m and DEGREE.search(p[: m.start()]) else [p]
        grades = [p for p in flat if GRADE.search(p) and not DEGREE.search(p)]
        degree, school, rest = _place([p for p in flat if p not in grades], DEGREE, SCHOOL)
        out.append({"degree": degree, "school": school, "location": "", "start": start, "end": end,
                    "details": ", ".join(grades + rest + details)})
    return out, left if out else lines


def _projects(lines):
    out: list[dict] = []
    marked = any(_is_bullet(x) for x in lines)
    for i, line in enumerate(lines):
        after_bullet = i and marked and not _is_bullet(line) and not (
            _looks_like_title(line) and i + 1 < len(lines) and _is_bullet(lines[i + 1]))
        if out and not out[-1]["link"] and not out[-1]["bullets"] and LINK.fullmatch(line.strip()):
            out[-1]["link"] = line.strip()
        elif _is_bullet(line) or after_bullet or (not marked and out and not _looks_like_title(line)):
            if not out:
                out.append({"name": "", "link": "", "bullets": []})
            if after_bullet and out[-1]["bullets"]:
                out[-1]["bullets"][-1] += " " + line
            else:
                out[-1]["bullets"].append(_unbullet(line))
        else:
            parts = _split_parts(line)
            m = LINK.search(line)
            link = m.group(0).rstrip(")") if m else ""
            name = next((p for p in parts if p != link), line).replace(link, "").strip(" ()\t") if link else " · ".join(parts)
            out.append({"name": name, "link": link, "bullets": []})
    return out


def _skills(lines):
    groups, loose = [], []
    text = [_unbullet(x) if _is_bullet(x) else x for x in lines]
    table = sum(x.count("\t") == 1 for x in text) >= 0.7 * len(text)  # a group, a gap, its skills
    for line in text:
        m = re.match(r"^([^:,\t]{2,40})" + (r"[:\t]" if table else ":") + r"\s*(.+)$", line)
        items = re.split(r"\s*[,;|•·\t]\s*", (m.group(2) if m else line).strip(" ."))
        items = [i for i in items if i]
        if m:
            groups.append({"group": m.group(1).strip(), "items": items})
        elif groups and line[:1].islower():
            groups[-1]["items"] += items
        else:
            loose += items
    if loose:
        groups.append({"group": "Skills" if not groups else "Other", "items": loose})
    return groups


def _contact(lines: list[str]) -> tuple[dict, list[str]]:
    basics = {"name": "", "headline": "", "email": "", "phone": "", "location": "", "links": [], "summary": ""}
    rest = []
    for line in lines:
        had = False
        if m := EMAIL.search(line):
            basics["email"] = basics["email"] or m.group(0)
            line, had = line.replace(m.group(0), "\t"), True
        for m in list(LINK.finditer(line)):
            url = safe_url(m.group(0))
            if url and len(basics["links"]) < 8:
                basics["links"].append({"label": m.group(0).split("://")[-1].removeprefix("www."), "url": url})
                line, had = line.replace(m.group(0), "\t"), True
        if m := PHONE.search(line):
            if 8 <= len(re.sub(r"\D", "", m.group(0))) <= 15:
                basics["phone"] = basics["phone"] or m.group(0).strip()
                line, had = line.replace(m.group(0), "\t"), True
        line = re.sub(r"\b(e-?mail|phone|mobile|cell|tel|address|linkedin|github|website|portfolio)\s*:?(?=\s|$)", "\t", line, flags=re.I)
        parts = [p for p in _split_parts(line) if len(p) > 1]
        if re.fullmatch(r"(curriculum vitae|resume|résumé|cv)(\s+of)?", " ".join(parts), re.I):
            continue
        if not basics["name"] and parts and not had and len(parts[0].split()) <= 7 and not re.search(r"\d", parts[0]):
            basics["name"] = parts[0].title() if parts[0].isupper() else parts[0]
            parts = parts[1:]
        for p in parts:
            if not basics["location"] and (had or "," in p) and len(p) < 80 and not ROLE.search(p):
                basics["location"] = p
            elif not basics["headline"] and len(p) < 90 and not p.endswith("."):
                basics["headline"] = p
            else:
                rest.append(p)
    if rest and len(" ".join(rest)) > 60:  # an unheaded paragraph at the top is the summary
        basics["summary"], rest = " ".join(rest), []
    return basics, rest


def read_text(text: str) -> dict:
    """{"doc": document, "leftover": lines we couldn't place}"""
    text = (text or "")[:MAX_CHARS]
    if len(text.strip()) < 40:
        raise CannotRead("Choose a file, or paste the text of your resume. A few lines aren't enough to work with.")
    sections: dict[str, list[str]] = {"top": []}
    here, other = "top", []
    for line in _lines(text):
        key = _heading_key(line)
        if key:
            here = key
            sections.setdefault(key, [])
            if key == "other":
                other.append(line.strip())
        elif here == "other":
            other.append(line)
        else:
            sections[here].append(line)
    basics, leftover = _contact(sections["top"] + sections.get("contact", []))
    if sections.get("summary"):
        basics["summary"] = " ".join(x.strip() for x in sections["summary"])
    jobs, left1 = _experience(sections.get("experience", []))
    education, left2 = _education(sections.get("education", []))
    leftover += left1 + left2 + other
    doc = {
        "schema_version": 1, "doc_type": "industry", "lang": "bn" if len(re.findall(r"[\u0980-\u09ff]", text)) > len(text) / 4 else "en",
        "basics": basics, "experience": jobs, "education": education,
        "projects": _projects(sections.get("projects", [])),
        "skills": _skills(sections.get("skills", [])),
        "languages": [x for line in sections.get("languages", []) for x in
                      (re.split(r"\s*[,;|·]\s*(?![^(]*\))", _unbullet(line) if _is_bullet(line) else line)) if x],
        "personal": [[p.strip() for p in re.split(r"\s*[:\t]\s*", line, maxsplit=1)] for line in sections.get("personal", [])
                     if re.search(r"[:\t]", line)],
    }
    return {"doc": doc, "leftover": leftover[:80]}
