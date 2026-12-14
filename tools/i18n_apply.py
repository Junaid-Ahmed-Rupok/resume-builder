"""Wrap the strings in tools/i18n_strings.py with {% translate %} and build the Bangla catalogue.

No gettext tools needed: this writes the .po (for people to edit) and compiles the .mo itself.
Run from the project folder:  python tools/i18n_apply.py
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from i18n_strings import BN, TEMPLATES  # noqa: E402


def wrap_templates() -> int:
    changed = 0
    for rel in TEMPLATES:
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        before = text
        for english in sorted(BN, key=len, reverse=True):
            esc = english.replace('"', '\\"')
            # Only bare text between a tag or template tag and the next tag: >Text< or %}Text<
            pattern = re.compile(r"(?<=[>}])(\s*)" + re.escape(english) + r"(\s*)(?=[<{])")
            text = pattern.sub(lambda m: f'{m.group(1)}{{% translate "{esc}" %}}{m.group(2)}', text)
        if text != before:
            if "i18n" not in text.split("\n", 1)[0]:
                first, rest = text.split("\n", 1)
                if "{% load " in first:
                    first = re.sub(r"\{% load ([^%]*?)\s*%\}", r"{% load \1 i18n %}", first, count=1)
                else:
                    first = "{% load i18n %}" + first
                text = first + "\n" + rest
            path.write_text(text, encoding="utf-8")
            changed += 1
    return changed


def po_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def write_po(path: Path) -> None:
    lines = ['msgid ""', 'msgstr ""', '"Content-Type: text/plain; charset=UTF-8\\n"', '"Language: bn\\n"',
             '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"', ""]
    for en, bn in BN.items():
        lines += [f'msgid "{po_escape(en)}"', f'msgstr "{po_escape(bn)}"', ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_mo(path: Path, extra: dict[str, str] | None = None) -> None:
    """GNU .mo format, the same layout Python's own Tools/i18n/msgfmt.py writes."""
    header = "Content-Type: text/plain; charset=UTF-8\nLanguage: bn\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
    messages = {"": header, **BN, **(extra or {})}
    keys = sorted(messages)
    ids = strs = b""
    offsets = []
    for k in keys:
        kb, vb = k.encode("utf-8"), messages[k].encode("utf-8")
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\0"
        strs += vb + b"\0"
    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    out = struct.pack("Iiiiiii", 0x950412DE, 0, n, 7 * 4, 7 * 4 + n * 8, 0, 0)
    out += struct.pack(f"{len(koffsets)}i", *koffsets) + struct.pack(f"{len(voffsets)}i", *voffsets)
    path.write_bytes(out + ids + strs)


if __name__ == "__main__":
    n = wrap_templates()
    folder = ROOT / "locale" / "bn" / "LC_MESSAGES"
    folder.mkdir(parents=True, exist_ok=True)
    write_po(folder / "django.po")
    write_mo(folder / "django.mo")
    print(f"Updated {n} template(s); wrote {len(BN)} Bangla strings to {folder}")
