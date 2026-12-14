"""Author names: split, turn into initials, and match the person's own name."""
from __future__ import annotations

import re
import unicodedata


def split_name(name: str) -> tuple[str, str]:
    """Return (family, given). Accepts "Jahan, Nusrat", "Nusrat Jahan", "de la Cruz, Juan", "Jahan, N."."""
    name = " ".join((name or "").split())
    if "," in name:
        family, _, given = name.partition(",")
        return family.strip(), given.strip()
    parts = name.split(" ")
    if len(parts) == 1:
        return parts[0], ""
    # Keep lowercase particles with the family name: "Ludwig van Beethoven" -> "van Beethoven".
    i = len(parts) - 1
    while i > 1 and parts[i - 1][:1].islower():
        i -= 1
    return " ".join(parts[i:]), " ".join(parts[:i])


def _first_grapheme(word: str) -> str:
    """First letter including any combining marks (so Bangla vowel signs stay attached)."""
    if not word:
        return ""
    out = word[0]
    for ch in word[1:]:
        if unicodedata.category(ch).startswith("M"):
            out += ch
        else:
            break
    return out


def initials(given: str) -> str:
    """"Nusrat Jahan" -> "N. J."; "Abu Kalam" -> "A. K."; "Jean-Paul" -> "J.-P."; "N." -> "N."."""
    out = []
    for word in given.replace(".", ". ").split():
        if not word.strip(".-"):
            continue
        out.append("-".join(_first_grapheme(p) + "." for p in word.strip(".").split("-") if p))
    return " ".join(out)


def name_key(name: str) -> str:
    """"Jahan, N." / "N. Jahan" / "Nusrat Jahan" -> "jahan n" for matching."""
    family, given = split_name(unicodedata.normalize("NFKC", name or ""))
    surname = re.sub(r"[^\w]", "", family).lower()
    first = re.sub(r"[^\w]", "", given)[:1].lower()
    return f"{surname} {first}".strip()
