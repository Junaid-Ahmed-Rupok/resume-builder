"""Sample documents (schema_version 1).

Used for: the editor's pre-filled sample, the landing-page demo, the template
gallery previews and the template acceptance test. All people here are
fictional.
"""

INDUSTRY_SAMPLE = {
    "schema_version": 1,
    "doc_type": "industry",
    "lang": "en",
    "basics": {
        "name": "Ayesha Rahman",
        "headline": "Data Analyst",
        "email": "ayesha.rahman@example.com",
        "phone": "+880 1700-000000",
        "location": "Dhaka, Bangladesh",
        "links": [
            {"label": "linkedin.com/in/ayesha-example", "url": "https://linkedin.com/in/ayesha-example"},
            {"label": "github.com/ayesha-example", "url": "https://github.com/ayesha-example"},
        ],
        "summary": (
            "Data analyst with 3 years of experience turning messy sales and operations data into "
            "dashboards that managers actually use. Comfortable with SQL, Python and Power BI, and "
            "happiest when a report replaces a weekly spreadsheet chore."
        ),
    },
    "experience": [
        {
            "role": "Data Analyst",
            "company": "Northwind Retail Ltd.",
            "location": "Dhaka",
            "start": "Mar 2023",
            "end": "Present",
            "bullets": [
                "Built a Power BI sales dashboard used by 40 regional managers, replacing 6 weekly Excel reports.",
                "Wrote SQL queries to clean 2 million transaction records, cutting month-end reporting from 3 days to 4 hours.",
                "Analysed customer churn with Python (pandas) and presented findings that shaped a loyalty pilot.",
                "Worked with the IT team to document data definitions for 120 fields.",
            ],
        },
        {
            "role": "Junior Business Analyst",
            "company": "Brightpath Logistics",
            "location": "Chattogram",
            "start": "Jan 2022",
            "end": "Feb 2023",
            "bullets": [
                "Tracked delivery delays across 18 routes and flagged the 3 causing most late shipments.",
                "Automated a daily stock report with Python, saving the operations team about 5 hours a week.",
                "Prepared weekly KPI summaries for senior management.",
            ],
        },
    ],
    "projects": [
        {
            "name": "Dhaka Air Quality Tracker",
            "link": "github.com/ayesha-example/aqi",
            "bullets": ["Collected public air-quality readings and built a small Streamlit app showing daily trends."],
        }
    ],
    "education": [
        {
            "degree": "B.Sc. in Statistics",
            "school": "University of Dhaka",
            "location": "Dhaka",
            "start": "2017",
            "end": "2021",
            "details": "CGPA 3.62 / 4.00",
        }
    ],
    "skills": [
        {"group": "Analysis", "items": ["SQL", "Python (pandas)", "Excel", "A/B testing", "Statistics"]},
        {"group": "Visualisation", "items": ["Power BI", "Tableau", "Matplotlib"]},
        {"group": "Ways of working", "items": ["Stakeholder communication", "Documentation", "Agile"]},
    ],
    "languages": ["English (fluent)", "Bangla (native)"],
}

# The same person, Bangladesh-convention variant, with Bangla text mixed in.
BD_SAMPLE = {
    **INDUSTRY_SAMPLE,
    "lang": "bn",
    "basics": {
        **INDUSTRY_SAMPLE["basics"],
        "name_bn": "আয়েশা রহমান",
        "summary": (
            "তিন বছরের অভিজ্ঞতাসম্পন্ন ডেটা অ্যানালিস্ট। বিক্রয় ও অপারেশনস ডেটা থেকে এমন ড্যাশবোর্ড তৈরি করি "
            "যা ম্যানেজাররা প্রতিদিন ব্যবহার করেন। SQL, Python ও Power BI-তে দক্ষ।"
        ),
    },
    "personal": [
        ("Father's name", "মোঃ আবদুর রহমান"),
        ("Mother's name", "রোকেয়া বেগম"),
        ("Date of birth", "১২ মার্চ ১৯৯৯"),
        ("Nationality", "Bangladeshi"),
        ("Permanent address", "গ্রাম: চরপাড়া, উপজেলা: মহাদেবপুর, জেলা: নওগাঁ"),
    ],
}

_AUTHORS_POOL = [
    "Hasan, M.", "Chowdhury, T.", "Islam, S.", "Akter, R.", "Smith, J.", "Müller, K.",
    "García, L.", "Okafor, C.", "Tanaka, H.", "Rahman, N.", "Das, P.", "সরকার, অ.",
]
_VENUES = [
    ("Journal of Machine Learning Research", "journal"),
    ("IEEE Transactions on Neural Networks and Learning Systems", "journal"),
    ("Proceedings of the AAAI Conference on Artificial Intelligence", "conference"),
    ("International Conference on Learning Representations (ICLR)", "conference"),
    ("arXiv preprint", "preprint"),
    ("Statistics in Medicine", "journal"),
]
_TOPICS = [
    "Amortized invariant learning for fair clinical risk prediction",
    "Calibrated uncertainty under distribution shift in hospital data",
    "Causal representation learning with partially observed confounders",
    "A reproducibility audit of fairness benchmarks",
    "Counterfactual explanations that respect causal structure",
    "Conformal prediction for ordinal outcomes",
    "Detecting representation collapse in invariant risk minimization",
    "Energy poverty mapping with multi-modal satellite data",
    "Robust treatment-effect estimation from electronic health records",
    "Fair ranking under noisy protected attributes",
]


def _publications(n: int = 34) -> list[dict]:
    pubs = []
    for i in range(n):
        venue, kind = _VENUES[i % len(_VENUES)]
        k = 2 + (i % 7)  # 2..8 authors, exercises "et al." rules later
        authors = [_AUTHORS_POOL[(i + j) % len(_AUTHORS_POOL)] for j in range(k)]
        me = i % k
        authors[me] = "Jahan, N."
        pubs.append({
            "kind": kind,
            "authors": authors,
            "me": me,
            "title": f"{_TOPICS[i % len(_TOPICS)]}{'' if i < len(_TOPICS) else f' (part {i // len(_TOPICS) + 1})'}",
            "venue": venue,
            "volume": "" if kind != "journal" else str(10 + i),
            "pages": "" if kind == "preprint" else f"{100 + i * 7}–{112 + i * 7}",
            "year": str(2026 - i // 5),
            "doi": "" if i % 4 == 3 else f"10.1234/example.{2026 - i // 5}.{i:03d}",
        })
    return pubs


ACADEMIC_SAMPLE = {
    "schema_version": 1,
    "doc_type": "academic",
    "lang": "en",
    "basics": {
        "name": "Nusrat Jahan, Ph.D.",
        "headline": "Assistant Professor of Computer Science",
        "email": "n.jahan@example.edu",
        "phone": "+1 555 010 0000",
        "location": "Department of Computer Science, Example State University",
        "links": [
            {"label": "orcid.org/0000-0000-0000-0000", "url": "https://orcid.org/0000-0000-0000-0000"},
            {"label": "nusratjahan.example.edu", "url": "https://nusratjahan.example.edu"},
        ],
    },
    "research_interests": [
        "Causal machine learning", "Trustworthy and fair AI", "Uncertainty quantification",
        "Machine learning for health", "Reproducible research",
    ],
    "education": [
        {"degree": "Ph.D. in Computer Science", "school": "University of Example", "location": "Toronto, Canada",
         "start": "2017", "end": "2022",
         "details": "Dissertation: Invariance and fairness in clinical machine learning. Advisor: Prof. A. Example."},
        {"degree": "M.Sc. in Statistics", "school": "University of Dhaka", "location": "Dhaka, Bangladesh",
         "start": "2015", "end": "2017", "details": "Thesis on robust estimation; first class."},
        {"degree": "B.Sc. in Computer Science and Engineering", "school": "Rajshahi University of Engineering & Technology",
         "location": "Rajshahi, Bangladesh", "start": "2010", "end": "2014", "details": "Graduated with distinction."},
    ],
    "appointments": [
        {"role": "Assistant Professor", "org": "Example State University", "start": "2024", "end": "Present"},
        {"role": "Postdoctoral Fellow", "org": "Institute for Example AI", "start": "2022", "end": "2024"},
    ],
    "publications": _publications(),
    "presentations": [
        {"title": f"Invited talk: {t}", "where": w, "year": y}
        for t, w, y in [
            ("Fairness that survives distribution shift", "Example Health AI Workshop, Boston", "2026"),
            ("Uncertainty you can act on", "Bangladesh Machine Learning Summit, Dhaka", "2025"),
            ("Causal ML for clinicians", "Grand Rounds, Example Medical Center", "2025"),
            ("Reproducibility as a research habit", "Open Science Week, Toronto", "2024"),
            ("Invariant learning in practice", "Example AI Seminar Series", "2023"),
            ("Ordinal prediction with guarantees", "Statistics Colloquium, Example University", "2023"),
        ]
    ],
    "grants": [
        {"title": "Fair and calibrated risk models for emergency care", "funder": "Example Science Foundation",
         "role": "Principal Investigator", "amount": "$480,000", "years": "2025–2028"},
        {"title": "Open benchmarks for trustworthy clinical AI", "funder": "Example Health Research Council",
         "role": "Co-Investigator", "amount": "$210,000", "years": "2024–2026"},
        {"title": "Doctoral fellowship", "funder": "University of Example", "role": "Fellow", "amount": "", "years": "2017–2021"},
    ],
    "teaching": [
        {"course": "CS 4410 Machine Learning", "where": "Example State University", "terms": "Fall 2024, Fall 2025, Fall 2026"},
        {"course": "CS 6800 Causal Inference for Data Science (new graduate course)", "where": "Example State University", "terms": "Spring 2025, Spring 2026"},
        {"course": "Teaching assistant, Probabilistic Machine Learning", "where": "University of Example", "terms": "2018–2020"},
    ],
    "awards": [
        {"title": "Best Paper Award", "where": "Example Conference on Health AI", "year": "2025"},
        {"title": "Early Career Researcher Award", "where": "Example State University", "year": "2025"},
        {"title": "Outstanding Reviewer", "where": "International Conference on Learning Representations", "year": "2023"},
        {"title": "Dean's Fellowship", "where": "University of Example", "year": "2017"},
    ],
    "service": [
        "Area chair, Conference on Example Learning (2025, 2026)",
        "Reviewer: JMLR, NeurIPS, ICML, ICLR, AAAI, Statistics in Medicine",
        "Organizer, Workshop on Trustworthy ML for Health (2024)",
        "Graduate admissions committee, Example State University (2024–present)",
        "Mentor, Bangladesh women-in-computing program (2021–present)",
    ],
    "skills": [
        {"group": "Programming", "items": ["Python", "PyTorch", "R", "SQL", "LaTeX"]},
        {"group": "Methods", "items": ["Causal inference", "Bayesian modelling", "Conformal prediction", "Survival analysis"]},
        {"group": "Languages", "items": ["English", "Bangla (বাংলা)"]},
    ],
    "references": [
        {"name": "Prof. A. Example", "title": "Professor of Computer Science, University of Example", "email": "a.example@example.edu"},
        {"name": "Dr. B. Sample", "title": "Director, Institute for Example AI", "email": "b.sample@example.org"},
        {"name": "Prof. মাহমুদা খাতুন", "title": "Professor of Statistics, University of Dhaka", "email": "m.khatun@example.ac.bd"},
    ],
}
