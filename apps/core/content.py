"""Copy shared by the landing page, template gallery and the Step 3 mockups."""

TEMPLATES = [
    {"key": "modern", "name": "Modern", "img": "img/templates/modern-en-A4.webp", "tag": "Clean, one accent colour", "kinds": "job ats",
     "desc": "Indigo headings, easy to scan. A safe choice for most jobs.", "badges": ["Hiring-software friendly", "1–2 pages"]},
    {"key": "classic", "name": "Classic", "img": "img/templates/classic-en-A4.webp", "tag": "Serif, traditional", "kinds": "job ats",
     "desc": "Serif type and small caps for law, finance and government roles.", "badges": ["Hiring-software friendly", "Formal"]},
    {"key": "minimal", "name": "Minimal", "img": "img/templates/minimal-en-A4.webp", "tag": "Dates in a side column", "kinds": "job ats",
     "desc": "Quiet layout with dates on the left. Good for design and tech.", "badges": ["Hiring-software friendly"]},
    {"key": "bd", "name": "Bangladesh format", "img": "img/templates/bd-bn-A4.webp", "tag": "Bangla, optional photo", "kinds": "job bd",
     "desc": "Career objective, personal details and an optional photo, as many Bangladeshi employers expect.", "badges": ["বাংলা", "Photo optional"]},
    {"key": "academic", "name": "Academic CV", "img": "img/templates/academic-en-bn-A4.webp", "tag": "Multi-page, APA or IEEE", "kinds": "academic", "academic": True,
     "desc": "Grouped, numbered publications with your name in bold and a running header.", "badges": ["Multi-page", "BibTeX and ORCID"]},
]
FAQ = [
    ("Is it really free to download?", "Yes. You can make and download your resume as a PDF without paying or giving us your email. Free PDFs carry a small “Made with {site}” line at the bottom of the last page."),
    ("Will the suggestions add things I haven't done?", "No. Suggestions only reword your own bullets to use the job's language. Missing skills are listed so you can decide, and we never add them for you."),
    ("Does it work with hiring software (ATS, applicant tracking systems)?", "The templates use real text, standard headings and a single reading order, which is what applicant tracking systems read best. No tool can promise a specific score."),
    ("Can I write in Bangla?", "Yes. The site has a Bangla interface, and every template prints Bangla and English correctly in the same document."),
    ("How is my data stored?", "Your draft stays in your browser until you create an account. Then it's saved to your account, and you can delete it at any time."),
]

# Facts about other sites, each read on their own pricing pages on COMPARE_CHECKED.
# Re-check every one before launch and every few months; update the date when you do.
COMPARE_CHECKED = "14 December 2026"
COMPARE_SOURCES = [("Zety pricing", "https://zety.com/pricing"), ("Resume.io pricing", "https://resume.io/pricing")]
COMPARE = [
    # (what, Seamline, Zety, Resume.io)
    ("Free download", "PDF in three templates, with one small footer line",
     "TXT only on the free plan", "TXT on the free plan (its help centre also mentions one PDF template)"),
    ("How paid access starts", "No trial to remember to cancel: pick monthly or yearly",
     "$1.95 for 14 days, then $25.95 every 4 weeks unless you cancel",
     "$2.95 for 7 days, then $29.95 every 4 weeks unless you cancel"),
    ("Longest plan", "$99 a year ($25 in lower-income countries)", "$71.40 a year",
     "$49.95 every 3 months"),
]
