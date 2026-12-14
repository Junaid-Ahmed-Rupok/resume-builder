"""Tailoring engine tests on 10 fixed job descriptions.

Expected results were written from reading each job post, before tuning: the
keywords a recruiter would expect a resume to show, and the traps a naive
matcher falls into ("R&D", "go-to-market", "200 ms", "react quickly", the
company's own name).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from apps.exports.samples import ACADEMIC_SAMPLE, BD_SAMPLE, INDUSTRY_SAMPLE
from apps.tailoring.engine import (
    NOT_SURE_NOTE, JDTooLongError, analyze_jd, apply_suggestion, find_matches, get_path, score_match,
    suggest_bullet_edits,
)
from apps.tailoring.skills import Skill, build_dictionary, register_provider, _extra_providers
from apps.tailoring.text import normalise, tokenize

from .resumes import DEV_RESUME, NURSE_RESUME, TEACHER_RESUME

JD_DIR = Path(__file__).parent / "fixtures" / "jds"


def jd(name: str) -> str:
    return (JD_DIR / f"{name}.txt").read_text(encoding="utf-8")


# name: (title, company, must include, must not include, top-3 must contain one of)
CASES = {
    "01_data_analyst": (
        "Data Analyst", "Northwind Retail",
        {"sql", "python", "pandas", "microsoft-excel", "power-bi", "postgresql", "a-b-testing", "data-analysis",
         "statistics", "communication", "bachelor-s-degree", "tableau", "dbt", "r-lang", "airflow"},
        {"go-lang", "sales"},
        {"sql", "python", "data-analysis"},
    ),
    "02_backend_python": (
        "Senior Backend Engineer (Python/Django)", "Brightpath Logistics",
        {"python", "django", "rest-apis", "celery", "redis", "postgresql", "docker", "github-actions", "aws",
         "pytest", "unit-testing", "system-design", "distributed-systems", "linux", "git", "kubernetes",
         "terraform", "go-lang", "mentoring"},
        {"logistics", "recruitment", "master-s-degree"},
        {"python", "django"},
    ),
    "03_frontend_react": (
        "Frontend Developer", "Kite Learning",
        {"react", "typescript", "next.js", "tailwind-css", "jest", "cypress", "figma", "javascript", "html", "css",
         "rest-apis", "graphql", "web-accessibility", "redux", "react-native"},
        {"go-lang", "r-lang"},
        {"javascript", "html", "css", "web-accessibility"},
    ),
    "04_registered_nurse": (
        "Registered Nurse - Medical Ward", "Evercare Hospital",
        {"registered-nurse", "patient-care", "vital-signs", "medication-administration", "clinical-documentation",
         "electronic-health-records", "triage", "infection-control", "care-planning", "bls", "acls", "nursing",
         "bachelor-s-degree", "teamwork", "attention-to-detail"},
        set(),
        {"registered-nurse"},
    ),
    "05_secondary_teacher": (
        "English Teacher (IGCSE)", "Sunbeams School",
        {"lesson-planning", "differentiated-instruction", "student-assessment", "classroom-management",
         "learning-management-systems", "parent-communication", "cambridge-curriculum", "english",
         "bachelor-s-degree", "master-s-degree", "english-language-teaching", "communication", "time-management"},
        set(),
        {"cambridge-curriculum", "english"},
    ),
    "06_digital_marketing": (
        "Digital Marketing Executive", "Shajgoj",
        {"digital-marketing", "seo", "content-marketing", "google-ads", "meta-ads", "google-analytics",
         "email-marketing", "social-media-marketing", "copywriting", "canva", "hubspot"},
        set(),
        {"digital-marketing", "social-media-marketing"},
    ),
    "07_accountant": (
        "Accounts Executive", "Meghna Agro Ltd.",
        {"accounting", "ifrs", "taxation", "auditing", "payroll", "budgeting", "tally", "microsoft-excel",
         "master-s-degree", "acca", "chartered-accountant", "financial-analysis"},
        set(),
        {"accounting"},
    ),
    "08_supply_chain": (
        "Supply Chain Coordinator", "Apex Garments",
        {"supply-chain-management", "procurement", "inventory-management", "sap", "vendor-management",
         "import-and-export", "logistics", "microsoft-excel", "merchandising", "negotiation", "problem-solving",
         "bachelor-s-degree"},
        set(),
        {"supply-chain-management", "procurement"},
    ),
    "09_ml_engineer": (
        "Machine Learning Engineer, NLP", "Banglalink Digital",
        {"machine-learning", "natural-language-processing", "large-language-models", "pytorch", "apache-spark",
         "airflow", "docker", "kubernetes", "aws", "mlops", "a-b-testing", "python", "sql", "statistics",
         "deep-learning", "master-s-degree", "ph.d", "computer-vision"},
        set(),
        {"machine-learning", "natural-language-processing"},
    ),
    "10_hr_recruiter": (
        "HR Executive (Recruitment)", "Pathao Ltd.",
        {"recruitment", "onboarding", "hris", "payroll", "employee-relations", "microsoft-office",
         "communication", "time-management", "attention-to-detail", "bachelor-s-degree", "mba"},
        {"operations-management"},
        {"recruitment"},
    ),
}


def test_ten_job_descriptions_are_covered():
    assert len(CASES) >= 10
    assert {p.stem for p in JD_DIR.glob("*.txt")} == set(CASES)


@pytest.mark.parametrize("name", sorted(CASES))
def test_analyze_jd(name):
    title, company, must, must_not, top = CASES[name]
    a = analyze_jd(jd(name))
    terms = [k.term for k in a.keywords]
    assert a.title == title
    assert a.company == company
    missing = must - set(terms)
    assert not missing, f"{name}: expected keywords not found: {sorted(missing)}"
    wrong = must_not & set(terms)
    assert not wrong, f"{name}: false positives: {sorted(wrong)}"
    assert set(terms[:3]) & top, f"{name}: top 3 were {terms[:3]}"
    weights = [k.weight for k in a.keywords]
    assert weights == sorted(weights, reverse=True)


def test_importance_follows_sections_and_markers():
    a = {k.term: k for k in analyze_jd(jd("01_data_analyst")).keywords}
    assert a["sql"].importance == "required"
    assert a["tableau"].importance == "preferred"
    assert a["sql"].weight > a["tableau"].weight
    acc = {k.term: k for k in analyze_jd(jd("07_accountant")).keywords}
    # "Master's degree ...; ACCA or CA part-qualified is a plus." The marker is clause-level.
    assert acc["master-s-degree"].importance == "required"
    assert acc["acca"].importance == "preferred"
    nurse = {k.term: k for k in analyze_jd(jd("04_registered_nurse")).keywords}
    assert nurse["bls"].importance == "required" and nurse["acls"].importance == "preferred"


def test_benefits_and_company_blurb_are_down_weighted():
    text = "Data Analyst\n\nRequirements\n- SQL\n\nBenefits\n- Free Python course and gym\n"
    terms = {k.term: k.weight for k in analyze_jd(text).keywords}
    assert "sql" in terms
    assert "python" not in terms  # only mentioned under Benefits


@pytest.mark.parametrize("text,expected", [
    ("C++, C# and .NET with Node.js", ["c++", "c#", "and", ".net", "with", "node.js"]),
    ("A/B testing", ["a", "b", "testing"]),
    ("problem-solving", ["problem", "solving"]),
    ("Uses SQL.", ["uses", "sql"]),
])
def test_tokenize(text, expected):
    assert [t.text for t in tokenize(normalise(text))] == expected


@pytest.mark.parametrize("text,present,absent", [
    ("Our R&D lab supports the go-to-market team.", set(), {"r-lang", "go-lang"}),
    ("Keep latency under 200 ms.", set(), {"master-s-degree"}),
    ("Teams react quickly to feedback.", set(), {"react"}),
    ("You excel at teamwork.", {"teamwork"}, {"microsoft-excel"}),
    ("Python, R and Go", {"python", "r-lang", "go-lang"}, set()),
    ("Experience in R or SPSS", {"r-lang", "spss"}, set()),
    ("MS in Computer Science; BA in English", {"master-s-degree", "bachelor-s-degree"}, set()),
    ("Postgres and MS Excel", {"postgresql", "microsoft-excel"}, set()),
    ("ASP.NET Core and React.js", {".net", "react"}, set()),
])
def test_matching_traps(text, present, absent):
    found = {m.term for m in find_matches(normalise(text))}
    assert present <= found, found
    assert not (absent & found), found


def test_jd_length_limit():
    with pytest.raises(JDTooLongError) as e:
        analyze_jd("SQL " * 3000, max_chars=10_000)
    assert e.value.limit == 10_000
    analyze_jd("SQL " * 100, max_chars=10_000)


# resume fixture: (job post, expected statuses)
MATCH_CASES = [
    (INDUSTRY_SAMPLE, "01_data_analyst", {
        "sql": "matched", "python": "matched", "pandas": "matched", "power-bi": "matched",
        "microsoft-excel": "matched", "statistics": "matched", "data-visualization": "matched",
        "a-b-testing": "weak", "tableau": "weak", "stakeholder-management": "weak",
        "postgresql": "missing", "dbt": "missing", "airflow": "missing", "r-lang": "missing",
    }),
    (DEV_RESUME, "02_backend_python", {
        "django": "matched", "postgresql": "matched", "docker": "matched", "pytest": "matched",
        "rest-apis": "matched", "git": "matched",
        "python": "matched",  # listed, and shown by Django in a bullet
        "redis": "weak", "aws": "weak", "linux": "weak",
        "celery": "missing", "kubernetes": "missing", "github-actions": "missing", "mentoring": "missing",
    }),
    (NURSE_RESUME, "04_registered_nurse", {
        "vital-signs": "matched", "electronic-health-records": "matched", "nursing": "matched",
        "bachelor-s-degree": "matched", "english": "matched", "bangla": "matched",
        "bls": "weak", "infection-control": "weak", "teamwork": "weak",
        "registered-nurse": "missing", "medication-administration": "missing", "acls": "missing",
    }),
    (TEACHER_RESUME, "05_secondary_teacher", {
        "cambridge-curriculum": "matched", "english": "matched", "bachelor-s-degree": "matched",
        "classroom-management": "weak", "learning-management-systems": "weak",
        "lesson-planning": "missing", "master-s-degree": "missing", "differentiated-instruction": "missing",
    }),
]


@pytest.mark.parametrize("resume,name,expected", MATCH_CASES, ids=[c[1] for c in MATCH_CASES])
def test_score_match_statuses(resume, name, expected):
    m = score_match(analyze_jd(jd(name)), resume)
    got = {r.keyword.term: r.status for r in m.results}
    wrong = {t: (got.get(t), s) for t, s in expected.items() if got.get(t) != s}
    assert not wrong, f"{name}: (got, expected) {wrong}"
    assert 0 <= m.score <= 100
    for r in m.results:
        if r.status != "missing":
            assert r.locations and all(get_path(resume, p) for p in r.locations)


def test_score_orders_resumes_sensibly():
    a = analyze_jd(jd("02_backend_python"))
    assert score_match(a, DEV_RESUME).score > score_match(a, NURSE_RESUME).score
    n = analyze_jd(jd("04_registered_nurse"))
    assert score_match(n, NURSE_RESUME).score > score_match(n, DEV_RESUME).score


def test_expected_suggestions():
    def sugs(resume, name):
        m = score_match(analyze_jd(jd(name)), resume)
        return {s.keyword.term: s for s in suggest_bullet_edits(m, resume, max_total=20)}

    dev = sugs(DEV_RESUME, "02_backend_python")
    assert dev["postgresql"].kind == "wording"
    assert "Django and PostgreSQL for" in dev["postgresql"].suggested
    assert dev["unit-testing"].kind == "evidence"
    assert dev["unit-testing"].suggested.startswith("Wrote pytest (unit testing) suites")
    assert dev["mentoring"].kind == "evidence"
    assert dev["kubernetes"].note == NOT_SURE_NOTE

    nurse = sugs(NURSE_RESUME, "04_registered_nurse")
    assert nurse["patient-care"].kind == "evidence"
    assert nurse["registered-nurse"].suggested is None
    assert nurse["registered-nurse"].note == NOT_SURE_NOTE

    analyst = sugs(INDUSTRY_SAMPLE, "01_data_analyst")
    assert analyst["postgresql"].kind == "sibling"
    assert "SQL (PostgreSQL) queries" in analyst["postgresql"].suggested
    assert analyst["postgresql"].note == NOT_SURE_NOTE


ALL_RESUMES = [INDUSTRY_SAMPLE, BD_SAMPLE, ACADEMIC_SAMPLE, DEV_RESUME, NURSE_RESUME, TEACHER_RESUME]
_WORD = re.compile(r"[\w%+#]+(?:\.[\w]+)*", re.UNICODE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*%?")


@pytest.mark.parametrize("name", sorted(CASES))
def test_suggestions_never_invent_facts(name):
    a = analyze_jd(jd(name))
    for resume in ALL_RESUMES:
        m = score_match(a, resume)
        for s in suggest_bullet_edits(m, resume, max_total=40):
            if s.kind in ("sibling", "add"):
                assert s.note == NOT_SURE_NOTE
            if s.suggested is None:
                assert s.kind == "add"
                continue
            assert s.original == normalise(get_path(resume, s.bullet_path))
            # No new numbers, ever.
            assert sorted(_NUMBER.findall(s.suggested)) == sorted(_NUMBER.findall(s.original))
            # Highlights point at the inserted keyword.
            for start, end in s.highlight_spans:
                assert 0 <= start < end <= len(s.suggested)
            if s.kind == "wording":
                continue
            # Everything the person wrote is still there, in order; only the keyword is added.
            (start, end), = s.highlight_spans
            assert s.suggested[start:end].lower() in (s.keyword.label.lower(), s.keyword.jd_wording.lower())
            orig_words = _WORD.findall(s.original)
            new_words = _WORD.findall(s.suggested)
            it = iter(new_words)
            assert all(w in it for w in orig_words), (s.original, s.suggested)


def test_max_per_bullet_and_apply():
    m = score_match(analyze_jd(jd("02_backend_python")), DEV_RESUME)
    out = suggest_bullet_edits(m, DEV_RESUME, max_total=40)
    paths = [s.bullet_path for s in out if s.suggested]
    assert len(paths) == len(set(paths))
    first = next(s for s in out if s.suggested)
    before = get_path(DEV_RESUME, first.bullet_path)
    new = apply_suggestion(DEV_RESUME, first)
    assert get_path(new, first.bullet_path) == first.suggested
    assert get_path(DEV_RESUME, first.bullet_path) == before  # original untouched
    edited = apply_suggestion(DEV_RESUME, first, text="My own wording.")
    assert get_path(edited, first.bullet_path) == "My own wording."
    add = next(s for s in out if s.suggested is None)
    with pytest.raises(ValueError):
        apply_suggestion(DEV_RESUME, add)


def test_deterministic():
    text = jd("09_ml_engineer")
    a1, a2 = analyze_jd(text), analyze_jd(text)
    assert a1 == a2
    assert suggest_bullet_edits(score_match(a1, INDUSTRY_SAMPLE), INDUSTRY_SAMPLE) == \
        suggest_bullet_edits(score_match(a2, INDUSTRY_SAMPLE), INDUSTRY_SAMPLE)


def test_extra_terms_from_admin_provider():
    extra = Skill("odoo", "Odoo", "tool", "erp", ("odoo erp",))

    def provider():
        return [extra]

    register_provider(provider)
    try:
        terms = [k.term for k in analyze_jd("ERP Officer\n\nRequirements\n- Odoo ERP and SAP").keywords]
        assert "odoo" in terms and "sap" in terms
    finally:
        _extra_providers.remove(provider)
        build_dictionary.cache_clear()
    assert "odoo" not in [k.term for k in analyze_jd("Requirements\n- Odoo").keywords]


@pytest.mark.django_db
def test_skill_term_admin_rows_join_the_dictionary():
    from apps.tailoring.models import SkillTerm

    SkillTerm.objects.create(label="Odoo", category="tool", group="erp", aliases="Odoo ERP\nOpenERP")
    try:
        terms = [k.term for k in analyze_jd("ERP Officer\n\nRequirements\n- OpenERP and SAP").keywords]
        assert "odoo" in terms
        SkillTerm.objects.filter(label="Odoo").update(active=False)
        build_dictionary.cache_clear()
        assert "odoo" not in [k.term for k in analyze_jd("Requirements\n- OpenERP").keywords]
    finally:
        SkillTerm.objects.all().delete()
