"""Bangla and English formats for what goes on the page: headings, dates and digits.

Dates on a resume are free text ("Mar 2023", "Present"). When the document's language
is Bangla, we turn the common English forms into Bangla ("মার্চ ২০২৩", "বর্তমান"); anything
we don't recognise is left exactly as typed. In English documents, Bangla digits become 0-9.
"""
from __future__ import annotations

import re

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
EN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

MONTHS_BN = {
    "jan": "জানুয়ারি", "feb": "ফেব্রুয়ারি", "mar": "মার্চ", "apr": "এপ্রিল", "may": "মে", "jun": "জুন",
    "jul": "জুলাই", "aug": "আগস্ট", "sep": "সেপ্টেম্বর", "oct": "অক্টোবর", "nov": "নভেম্বর", "dec": "ডিসেম্বর",
}
WORDS_BN = {"present": "বর্তমান", "current": "বর্তমান", "now": "বর্তমান", "ongoing": "চলমান",
            "expected": "প্রত্যাশিত"}

_MONTH_RE = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?", re.IGNORECASE)
_WORD_RE = re.compile(r"\b(" + "|".join(WORDS_BN) + r")\b", re.IGNORECASE)

HEADINGS_BN = {
    "About": "পরিচিতি", "Profile": "প্রোফাইল", "Summary": "সারসংক্ষেপ", "Career Objective": "ক্যারিয়ারের লক্ষ্য",
    "Experience": "অভিজ্ঞতা", "Professional Experience": "পেশাগত অভিজ্ঞতা", "Employment History": "কর্মজীবন",
    "Contact": "যোগাযোগ", "Education": "শিক্ষা", "Academic Qualification": "শিক্ষাগত যোগ্যতা", "Skills": "দক্ষতা", "Projects": "প্রকল্প",
    "Personal Details": "ব্যক্তিগত তথ্য", "References": "রেফারেন্স", "Languages": "ভাষা",
    "Research Interests": "গবেষণার আগ্রহ", "Publications": "প্রকাশনা", "Teaching": "শিক্ষকতা",
    "Academic Appointments": "একাডেমিক পদ", "Grants and Funding": "অনুদান ও অর্থায়ন",
    "Awards and Honors": "পুরস্কার ও সম্মাননা", "Conferences and Presentations": "সম্মেলন ও উপস্থাপনা",
    "Academic Service": "একাডেমিক সেবা", "Journal articles": "জার্নাল প্রবন্ধ", "Conference papers": "সম্মেলন প্রবন্ধ",
    "Book chapters": "বইয়ের অধ্যায়", "Theses": "থিসিস", "Preprints": "প্রিপ্রিন্ট", "Other": "অন্যান্য",
    "Made with": "তৈরি করা হয়েছে", "Page": "পৃষ্ঠা", "of": "এর",
}


def is_bn(lang) -> bool:
    return (lang or "en") == "bn"


def heading(text: str, lang) -> str:
    return HEADINGS_BN.get(text, text) if is_bn(lang) else text


def digits(value, lang) -> str:
    text = "" if value is None else str(value)
    return text.translate(BN_DIGITS) if is_bn(lang) else text.translate(EN_DIGITS)


def date_text(value, lang) -> str:
    """'Mar 2023' -> 'মার্চ ২০২৩' in Bangla documents; unknown text is kept as typed."""
    text = "" if value is None else str(value)
    if not is_bn(lang):
        return text.translate(EN_DIGITS)
    text = _MONTH_RE.sub(lambda m: MONTHS_BN[m.group(1).lower()[:3]], text)
    text = _WORD_RE.sub(lambda m: WORDS_BN[m.group(1).lower()], text)
    return text.translate(BN_DIGITS)
