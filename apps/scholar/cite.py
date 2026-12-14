"""APA 7 and IEEE reference formatting.

format_reference() returns a list of (text, style) pieces, style being "" | "i" | "b".
to_html() escapes and wraps them; to_text() is for tests and plain exports.
The person's own name (matched with name_key) is bold in both styles.
"""
from __future__ import annotations

from django.utils.html import escape

from .names import initials, name_key, split_name

STYLES = [("apa", "APA 7"), ("ieee", "IEEE")]
APA_MAX = 20          # APA 7: list up to 20 authors; with 21 or more, first 19, an ellipsis, then the last.
IEEE_MAX = 6          # IEEE: more than 6 authors -> first author et al.

Piece = tuple[str, str]


def _apa_name(a: str) -> str:
    family, given = split_name(a)
    ini = initials(given)
    return f"{family}, {ini}" if ini else family


def _ieee_name(a: str) -> str:
    family, given = split_name(a)
    ini = initials(given)
    return f"{ini} {family}" if ini else family


def _author_pieces(authors: list[str], me: str, style: str) -> list[Piece]:
    others = bool(authors) and authors[-1] == "others"
    names = [a for a in authors if a and a != "others"]
    fmt = _apa_name if style == "apa" else _ieee_name
    my_key = name_key(me) if me else ""

    def piece(a):
        return (fmt(a), "b" if my_key and name_key(a) == my_key else "")

    pieces: list[Piece] = []
    if style == "ieee":
        if len(names) > IEEE_MAX or (others and names):
            pieces = [piece(names[0]), (" et al.", "")]
        else:
            for i, a in enumerate(names):
                if i:
                    pieces.append((", and " if i == len(names) - 1 and len(names) > 2 else
                                   " and " if i == len(names) - 1 else ", ", ""))
                pieces.append(piece(a))
        return pieces
    # APA
    if len(names) >= APA_MAX + 1:
        shown = names[: APA_MAX - 1]
        for a in shown:
            pieces += [piece(a), (", ", "")]
        pieces += [("… ", ""), piece(names[-1])]
        return pieces
    for i, a in enumerate(names):
        if i:
            pieces.append((", & " if i == len(names) - 1 and not others else ", ", ""))
        pieces.append(piece(a))
    if others and names:
        pieces.append((", et al.", ""))
    return pieces


def _end(text: str) -> str:
    """Add a full stop unless the text already ends with punctuation."""
    return text if text[-1:] in ".?!" else text + "."


def _apa(p: dict, me: str) -> list[Piece]:
    kind = p.get("kind")
    out = _author_pieces(p.get("authors") or [], me, "apa")
    year = p.get("year") or "n.d."
    if out:
        last = out[-1][0]
        out.append((" " if last.endswith(".") else ". ", ""))
    out.append((f"({year}). ", ""))
    title, venue = p.get("title", ""), p.get("venue", "")
    doi = f" https://doi.org/{p['doi']}" if p.get("doi") else ""
    pages, vol, issue, pub = p.get("pages", ""), p.get("volume", ""), p.get("issue", ""), p.get("publisher", "")
    if kind == "thesis":
        out.append((title, "i"))
        bracket = ", ".join(x for x in (venue or "Doctoral dissertation", pub) if x)
        out.append((f" [{bracket}].", ""))
    elif kind == "journal" or (kind == "preprint" and vol):
        out.append((_end(title) + " ", ""))
        if venue:
            out.append((venue, "i"))
            if vol:
                out += [(", ", ""), (vol, "i")]
                if issue:
                    out.append((f"({issue})", ""))
            if pages:
                out.append((f", {pages}", ""))
            out.append((".", ""))
    elif kind in ("conference", "chapter"):
        out.append((_end(title) + " ", ""))
        if venue:
            out += [("In ", ""), (venue, "i")]
            if pages:
                out.append((f" (pp. {pages})", ""))
            out.append((".", ""))
        if pub:
            out.append((f" {_end(pub)}", ""))
    elif kind == "preprint":
        out.append((title, ""))
        out.append((" [Preprint]. ", ""))
        if venue:
            out += [(venue, "i"), (".", "")]
    else:
        out.append((_end(title), "i"))
        rest = ". ".join(x for x in (venue, pub) if x)
        if rest:
            out.append((f" {_end(rest)}", ""))
    if doi:
        out.append((doi, ""))
    return out


def _ieee(p: dict, me: str) -> list[Piece]:
    kind = p.get("kind")
    out = _author_pieces(p.get("authors") or [], me, "ieee")
    if out:
        out.append((", ", ""))
    title, venue = p.get("title", ""), p.get("venue", "")
    year, vol, issue, pages, pub = (p.get(k, "") for k in ("year", "volume", "issue", "pages", "publisher"))
    parts: list[str] = []
    if kind == "thesis":
        out.append((f"“{title},” ", ""))
        degree = {"Doctoral dissertation": "Ph.D. dissertation", "Master's thesis": "M.S. thesis"}.get(venue, venue)
        parts = [x for x in (degree, pub, year) if x]
        out.append((", ".join(parts) + ".", ""))
    else:
        out.append((f"“{title},” ", ""))
        if kind in ("conference", "chapter") and venue:
            out += [("in ", ""), (venue, "i")]
        elif venue:
            out.append((venue, "i"))
        if kind == "preprint" and not vol:
            parts.append("preprint")
        if kind in ("conference", "chapter"):
            if kind == "chapter" and pub:
                parts.append(pub)
            if year:
                parts.append(year)
            if pages:
                parts.append(("p. " if "–" not in pages and "-" not in pages else "pp. ") + pages)
            pages = year = pub = ""
        if vol:
            parts.append(f"vol. {vol}")
        if issue:
            parts.append(f"no. {issue}")
        if pages:
            parts.append(("p. " if "–" not in pages and "-" not in pages else "pp. ") + pages)
        if kind == "chapter" and pub:
            parts.append(pub)
        if year:
            parts.append(year)
        tail = ", ".join(parts)
        if venue:
            out.append(((", " + tail if tail else "") + ".", ""))
        else:
            out.append(((tail + ".") if tail else "", ""))
    if p.get("doi"):
        out.append((f" doi: {p['doi']}.", ""))
    return out


def format_reference(p: dict, style: str = "apa", me: str = "") -> list[Piece]:
    pieces = _ieee(p, me) if style == "ieee" else _apa(p, me)
    # Tidy: no doubled spaces or ".." made by joining.
    text = [(t, s) for t, s in pieces if t]
    return text


def to_text(pieces: list[Piece]) -> str:
    return " ".join("".join(t for t, _ in pieces).split()).replace("..", ".").replace(" ,", ",")


def to_html(pieces: list[Piece]) -> str:
    out = []
    for text, style in pieces:
        t = escape(text)
        out.append(f"<i>{t}</i>" if style == "i" else f'<strong class="me">{t}</strong>' if style == "b" else t)
    html = "".join(out)
    return " ".join(html.split()).replace("..", ".")
