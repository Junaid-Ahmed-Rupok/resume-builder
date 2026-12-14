import io
import json

import pytest
from django.contrib.auth import get_user_model
from docx import Document as Docx

from apps.documents.schema import clean_document
from apps.exports.samples import ACADEMIC_SAMPLE, INDUSTRY_SAMPLE
from apps.exports.word import build_docx

pytestmark = pytest.mark.django_db


def _text(data: bytes) -> str:
    return "\n".join(p.text for p in Docx(io.BytesIO(data)).paragraphs)


def test_industry_docx_has_content():
    doc = clean_document(INDUSTRY_SAMPLE)
    text = _text(build_docx(doc))
    assert doc["basics"]["name"] in text
    assert doc["experience"][0]["bullets"][0] in text
    assert "EXPERIENCE" in text


def test_academic_docx_has_publications():
    doc = clean_document(ACADEMIC_SAMPLE)
    text = _text(build_docx(doc))
    assert doc["publications"][0]["title"][:25] in text


def test_bangla_headings():
    doc = clean_document({**INDUSTRY_SAMPLE, "lang": "bn"})
    assert "অভিজ্ঞতা" in _text(build_docx(doc))


def test_word_export_premium_only(client, settings):
    payload = {"doc": json.dumps(INDUSTRY_SAMPLE), "template": "modern", "page_size": "A4"}
    assert client.post("/export/word/", payload).status_code == 403
    user = get_user_model().objects.create_user("p@example.com", "p@example.com", "pw-123456789")
    client.force_login(user)
    assert client.post("/export/word/", payload).status_code == 403
    settings.PREMIUM_FOR_EVERYONE = True
    r = client.post("/export/word/", payload)
    assert r.status_code == 200
    assert r["Content-Disposition"].endswith('.docx"')
    assert r.content[:2] == b"PK"
