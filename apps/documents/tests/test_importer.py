"""An old resume, in the shapes people really have them, as an editor document."""
import io

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.documents.importer import CannotRead, read_file, read_text
from apps.exports.samples import INDUSTRY_SAMPLE
from apps.exports.tasks import make_pdf
from apps.exports.word import build_docx

PASTED = """CURRICULUM VITAE
TANVIR HASAN
Dhaka, Bangladesh | tanvir@example.com | +880 1711-223344 | linkedin.com/in/tanvirh
Career Objective
To work as an engineer in a
growing company.
Work Experience:
Kite Payments Ltd.
Software Engineer
April 2023 - Present
- Built an API for payouts
- Cut response time
  from 480 to 140 ms
Meghna Logistics, Dhaka
Junior Developer (07/2021 - 03/2023)
- Wrote a tracking service.
Education
B.Sc. in CSE, Khulna University of Engineering & Technology
2017 - 2021
CGPA: 3.55 out of 4.00
Skills
Python, Django, SQL
References
Dr. X, KUET"""


@pytest.fixture(autouse=True)
def _clear():
    cache.clear()


@pytest.mark.parametrize("template", ["modern", "classic", "minimal", "bold", "sidebar"])
def test_pdfs_come_back_with_jobs_and_bullets_in_place(template):
    doc = read_text(read_file("cv.pdf", make_pdf(template, INDUSTRY_SAMPLE)))["doc"]
    want = INDUSTRY_SAMPLE["experience"]
    assert doc["basics"]["name"] == "Ayesha Rahman" and doc["basics"]["email"] == "ayesha.rahman@example.com"
    assert [(j["role"], j["company"], j["start"], j["bullets"]) for j in doc["experience"]] == [
        (j["role"], j["company"], j["start"], j["bullets"]) for j in want]
    assert doc["education"][0]["school"].startswith("University of Dhaka")
    assert {"SQL", "Tableau"} <= {i for g in doc["skills"] for i in g["items"]}


def test_word_file():
    doc = read_text(read_file("cv.docx", build_docx(INDUSTRY_SAMPLE)))["doc"]
    assert [j["company"] for j in doc["experience"]] == ["Northwind Retail Ltd.", "Brightpath Logistics"]
    assert doc["skills"][0]["items"] == INDUSTRY_SAMPLE["skills"][0]["items"]


def test_pasted_text_and_what_is_left_over():
    r = read_text(PASTED)
    d = r["doc"]
    assert d["basics"]["name"] == "Tanvir Hasan" and d["basics"]["phone"] == "+880 1711-223344"
    assert d["basics"]["summary"] == "To work as an engineer in a growing company."
    assert [(j["role"], j["company"]) for j in d["experience"]] == [
        ("Software Engineer", "Kite Payments Ltd."), ("Junior Developer", "Meghna Logistics")]
    assert d["experience"][0]["bullets"][1] == "Cut response time from 480 to 140 ms"
    assert "CGPA" in d["education"][0]["details"]
    assert "Dr. X, KUET" in r["leftover"]


@pytest.mark.parametrize("name,data", [("a.pdf", b"%PDF-1.4 broken"), ("a.docx", b"PK\x03\x04junk"), ("a.png", b"\x89PNG....")])
def test_unreadable_files_say_what_to_do(name, data):
    with pytest.raises(CannotRead, match="paste|Paste"):
        read_file(name, data)


def test_locked_pdf_says_so():
    from pypdf import PdfReader, PdfWriter

    w = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf("modern", INDUSTRY_SAMPLE))))
    w.encrypt("secret", algorithm="RC4-128")
    out = io.BytesIO()
    w.write(out)
    with pytest.raises(CannotRead, match="password"):
        read_file("a.pdf", out.getvalue())


def test_endpoint(client, db):
    r = client.post("/editor/import/", {"file": SimpleUploadedFile("cv.pdf", make_pdf("modern", INDUSTRY_SAMPLE))})
    assert r.status_code == 200 and r.json()["doc"]["experience"][0]["role"] == "Data Analyst"
    r = client.post("/editor/import/", {"text": "hi"})
    assert r.status_code == 400 and "paste" in r.json()["error"]


def test_endpoint_refuses_big_files(client, db, settings):
    settings.MAX_RESUME_FILE_BYTES = 1000
    r = client.post("/editor/import/", {"file": SimpleUploadedFile("cv.pdf", b"%PDF" + b"x" * 2000)})
    assert r.status_code == 400 and "over" in r.json()["error"]
