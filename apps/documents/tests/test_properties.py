"""Property-based tests: rules that must hold for any input, tried on hundreds of invented ones.

Hypothesis looks for the smallest input that breaks a rule. A corpus study of 40 Python projects found that one such
test catches about 50 times as many seeded faults as an average unit test (doi.org/10.1145/3764068).
"""
import json

import pytest
from django.core.cache import cache
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from apps.documents.importer import CannotRead, read_file, read_text
from apps.documents.schema import TEMPLATES_BY_TYPE, clean_document
from apps.exports.pdf import render_document_html
from apps.exports.word import build_docx

anything = st.recursive(st.none() | st.booleans() | st.integers() | st.floats() | st.text(max_size=30),
                        lambda x: st.lists(x, max_size=4) | st.dictionaries(st.text(max_size=8), x, max_size=4), max_leaves=12)
KEYS = ["basics", "experience", "projects", "education", "skills", "languages", "personal", "publications", "accent", "lang", "doc_type"]
junk_document = st.dictionaries(st.sampled_from(KEYS), anything, max_size=8)

line = st.text(alphabet=st.characters(blacklist_categories=()), max_size=60)
real_document = st.fixed_dictionaries({
    "doc_type": st.just("industry"), "schema_version": st.just(1), "lang": st.sampled_from(["en", "bn"]),
    "basics": st.fixed_dictionaries({"name": line, "headline": line, "email": line, "phone": line, "location": line, "summary": line,
                                     "links": st.lists(st.fixed_dictionaries({"label": line, "url": line}), max_size=2)}),
    "experience": st.lists(st.fixed_dictionaries({"role": line, "company": line, "location": line, "start": line, "end": line,
                                                  "bullets": st.lists(line, max_size=3)}), max_size=2),
    "projects": st.lists(st.fixed_dictionaries({"name": line, "link": line, "bullets": st.lists(line, max_size=2)}), max_size=2),
    "education": st.lists(st.fixed_dictionaries({"degree": line, "school": line, "start": line, "end": line, "details": line}), max_size=2),
    "skills": st.lists(st.fixed_dictionaries({"group": line, "items": st.lists(line, max_size=3)}), max_size=2),
    "languages": st.lists(line, max_size=2),
})
slow = settings(deadline=None, max_examples=60, suppress_health_check=[HealthCheck.too_slow])
RESUME_WORDS = st.sampled_from(["Experience", "EDUCATION", "Skills:", "• Built", "- Ran", "2019 - 2021", "Mar 2020 – Present", "B.Sc.", "University of X",
                                "a@b.co", "+880 1711-223344", "|", "·", "\t", "•", "Page 1 of 2", "CGPA 3.5", "অভিজ্ঞতা", "E X P E R I E N C E", ","])
resume_like = st.lists(st.lists(RESUME_WORDS | line, max_size=5).map(" ".join), min_size=1, max_size=30).map("\n".join)


@given(junk_document)
@slow
def test_any_junk_becomes_a_safe_document(doc):
    clean = clean_document(doc)
    assert clean == clean_document(clean)  # cleaning twice changes nothing
    json.dumps(clean)


@given(real_document)
@slow
def test_every_template_shows_any_document_without_letting_code_through(doc):
    doc["basics"]["summary"] = "<script>alert(1)</script>"
    clean = clean_document(doc)
    for key, _label in TEMPLATES_BY_TYPE["industry"]:
        assert "<script>alert" not in render_document_html(key, clean)


@given(real_document)
@slow
def test_word_file_survives_any_text(doc):
    assert build_docx(clean_document(doc)).startswith(b"PK")


@given(resume_like)
@settings(deadline=None, max_examples=300)
def test_importer_never_breaks_and_gives_a_clean_document(text):
    try:
        result = read_text(text)
    except CannotRead:
        return
    clean_document(result["doc"])
    assert all(isinstance(x, str) for x in result["leftover"])


@given(st.binary(max_size=300), st.sampled_from([b"%PDF-1.4\n", b"PK\x03\x04", b""]), st.sampled_from(["a.pdf", "a.docx", "a.txt"]))
@settings(deadline=None, max_examples=150)
def test_damaged_files_get_an_explanation_not_a_crash(data, start, name):
    try:
        read_file(name, start + data)
    except CannotRead as exc:
        assert str(exc)


@pytest.mark.django_db
def test_preview_answers_odd_documents(client):
    for doc in ("[]", "null", "{", '{"basics": 5}', '{"experience": [null, 3, {"bullets": "x"}]}', '{"doc_type": "zzz"}'):
        cache.clear()
        assert client.post("/editor/preview/", {"doc": doc, "template": "modern", "page_size": "A4"}).status_code in (200, 400), doc
