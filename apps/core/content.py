"""Copy shared by the landing page, template gallery and the Step 3 mockups."""

TEMPLATES = [
    {"key": "modern", "name": "Modern", "img": "img/templates/modern-en-A4.webp", "tag": "Clean, one colour", "kinds": "job ats",
     "desc": "Coloured headings, easy to scan. A safe choice for most jobs.", "badges": ["Hiring-software friendly", "1–2 pages"]},
    {"key": "classic", "name": "Classic", "img": "img/templates/classic-en-A4.webp", "tag": "Serif, traditional", "kinds": "job ats",
     "desc": "Serif type and small caps for law, finance and government roles.", "badges": ["Hiring-software friendly", "Formal"]},
    {"key": "minimal", "name": "Minimal", "img": "img/templates/minimal-en-A4.webp", "tag": "Dates in a side column", "kinds": "job ats",
     "desc": "Quiet layout with dates on the left. Good for design and tech.", "badges": ["Hiring-software friendly"]},
    {"key": "bold", "name": "Bold", "img": "img/templates/bold-en-A4.webp", "tag": "Colour band, skills as tags", "kinds": "job",
     "desc": "A band of colour across the top. For marketing, sales and start-ups.", "badges": ["8 colours", "1–2 pages"]},
    {"key": "sidebar", "name": "Sidebar", "img": "img/templates/sidebar-en-A4.webp", "tag": "Skills in a side panel", "kinds": "job",
     "desc": "Contact, skills and education in a coloured panel. Best when a person reads it first.", "badges": ["8 colours"]},
    {"key": "bd", "name": "Bangladesh format", "img": "img/templates/bd-bn-A4.webp", "tag": "Bangla, optional photo", "kinds": "job bd",
     "desc": "Career objective, personal details and an optional photo, as many Bangladeshi employers expect.", "badges": ["বাংলা", "Photo optional"]},
    {"key": "academic", "name": "Academic CV", "img": "img/templates/academic-en-bn-A4.webp", "tag": "Multi-page, APA or IEEE", "kinds": "academic", "academic": True,
     "desc": "Grouped, numbered publications with your name in bold and a running header.", "badges": ["Multi-page", "BibTeX and ORCID"]},
]
FAQ = [
    ("Is it really free to download?", "Yes. You can make and download your resume as a PDF without paying or giving us your email. Free PDFs carry a small “Made with {site}” line at the bottom of the last page."),
    ("What happens when a Premium pass ends?", "Nothing is charged. Your documents stay in your account and you can still open them and download with the free templates. Buy another pass only if you want one."),
    ("Can I bring in the resume I already have?", "Yes. Drop in a PDF or Word file, or paste the text. We read it on our own server, fill in the boxes, and don't keep the file. Check the result: old layouts can confuse any reader."),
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
    ("Free download", "PDF in three templates and eight colours, with one small footer line",
     "TXT only on the free plan", "TXT on the free plan (its help centre also mentions one PDF template)"),
    ("How paid access starts", "A pass you buy once: 30 days or a year. It never renews",
     "$1.95 for 14 days, then $25.95 every 4 weeks unless you cancel",
     "$2.95 for 7 days, then $29.95 every 4 weeks unless you cancel"),
    ("Longest plan", "$99 for a year ($25 in lower-income countries, ৳799 in Bangladesh)", "$71.40 a year",
     "$49.95 every 3 months"),
]

# The resume being woven in the home page's hero: one person, the same facts, worded for three jobs.
# *Stars* mark the words that match the job post.
LOOM_ROWS = [("name", "font-display text-2xl font-bold leading-tight"), ("headline", "font-semibold text-primary-700"),
             ("contact", "text-ink-500"), ("h1", "loom-row--head"), ("role1", "font-semibold"), ("b1", ""), ("b2", ""), ("b3", ""),
             ("role2", "mt-1.5 font-semibold"), ("b4", ""), ("b5", ""), ("h2", "loom-row--head"), ("s1", ""), ("s2", "")]
_SAME = {"name": "Ayesha Rahman", "contact": "ayesha@example.com, Dhaka", "h1": "Experience", "h2": "Skills",
         "role1": "Northwind Retail, 2023 to present", "role2": "Brightpath Logistics, 2022 to 2023"}
LOOM_JOBS = [
    {"job": "Data analyst, retail bank", "rows": {**_SAME, "headline": "Data Analyst",
        "b1": "Built a *Power BI* dashboard 40 regional managers use", "b2": "Cleaned 2 million transactions with *SQL*",
        "b3": "Analysed *customer churn* in *Python* for a loyalty pilot", "b4": "Automated a daily stock report in *Python*",
        "b5": "Found 3 causes behind most late deliveries", "s1": "*SQL*, *Python*, *Power BI*", "s2": "Statistics, Excel, documentation"}},
    {"job": "Operations analyst, courier", "rows": {**_SAME, "headline": "Operations Analyst",
        "b1": "Cut *month-end reporting* from 3 days to 4 hours", "b2": "Replaced 6 weekly Excel reports with one dashboard",
        "b3": "Documented 120 data fields with the IT team", "b4": "Tracked *delivery delays* across 18 *routes*",
        "b5": "Saved the *operations* team 5 hours a week", "s1": "*Process improvement*, *Excel*, SQL", "s2": "*Reporting*, Power BI, Python"}},
    {"job": "Business analyst, retailer", "rows": {**_SAME, "headline": "Business Analyst",
        "b1": "Gave 40 managers one shared view of *sales*", "b2": "Shaped a *loyalty* pilot from *customer* churn findings",
        "b3": "Agreed data definitions with *stakeholders* in IT", "b4": "Prepared weekly *KPI* summaries for senior managers",
        "b5": "Flagged the 3 causes of most late shipments", "s1": "*Stakeholder communication*, *KPIs*", "s2": "Power BI, Excel, SQL, Python"}},
]
