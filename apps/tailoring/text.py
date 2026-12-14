"""Text helpers shared by the tailoring engine and the skills dictionary.

Tokens keep characters that matter in skill names (c++, c#, node.js, .net) and
split on spaces, hyphens, slashes and other punctuation, so "problem-solving",
"problem solving" and "A/B testing" all normalise the same way.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# A token starts with a letter or digit, may contain + and #, and may contain
# inner dots ("node.js", "3.5"). A trailing full stop is never part of it.
_TOKEN_RE = re.compile(r"\.?[a-z0-9][a-z0-9+#]*(?:\.[a-z0-9+#]+)*", re.IGNORECASE)

_REPLACEMENTS = {
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-",
    "‘": "'", "’": "'", "“": '"', "”": '"', " ": " ",
}


@dataclass(frozen=True)
class Token:
    text: str      # lower-case form used for matching
    raw: str       # as written
    start: int     # character offsets in the normalised source string
    end: int


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    for a, b in _REPLACEMENTS.items():
        text = text.replace(a, b)
    return text


def tokenize(text: str) -> list[Token]:
    """Tokenize already-normalised text, keeping offsets."""
    out = []
    for m in _TOKEN_RE.finditer(text):
        raw = m.group(0)
        start = m.start()
        # A leading dot is only kept for ".net"-style names ("the .NET stack"),
        # not for the end of a sentence (".Built ...").
        if raw.startswith(".") and not (raw.lower() == ".net" and (start == 0 or text[start - 1] in " (,/")):
            raw, start = raw[1:], start + 1
        out.append(Token(raw.lower(), raw, start, m.end()))
    return out


def phrase_key(phrase: str) -> tuple[str, ...]:
    """Normalise a dictionary alias to the token tuple used for lookup."""
    return tuple(t.text for t in tokenize(normalise(phrase)))
