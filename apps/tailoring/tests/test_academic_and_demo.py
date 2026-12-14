"""Landing-page tailoring demo and program/professor tailoring."""
import copy
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from apps.exports.samples import ACADEMIC_SAMPLE
from apps.tailoring.academic import match_program
from apps.tailoring.views import DEMO_JD, demo_context

PROGRAM = ("Our lab works on remote sensing and machine learning for climate adaptation. We use satellite imagery, "
           "synthetic aperture radar and deep learning to map floods and crop yield. Students with experience in "
           "Python, geospatial analysis and time series are encouraged to apply.")
premium = override_settings(PREMIUM_FOR_EVERYONE=True, DEBUG=True)


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_demo_context_reports_a_real_after_score():
    ctx = demo_context(DEMO_JD)
    assert "error" not in ctx
    assert 0 <= ctx["score"] <= ctx["after"] <= 100
    assert ctx["matched"] and ctx["suggestions"]


def test_demo_endpoint(client, db):
    r = client.post("/tailor/demo/", {"jd": DEMO_JD})
    assert r.status_code == 200 and "Northwind" in r.content.decode()
    assert client.post("/tailor/demo/", {"jd": ""}).status_code == 400


def test_match_program_finds_overlap_and_gaps():
    result = match_program(PROGRAM, copy.deepcopy(ACADEMIC_SAMPLE))
    labels = {t.label.lower() for t in result.topics}
    assert "remote sensing" in labels
    assert 0 <= result.score <= 100
    assert result.advice


def test_program_endpoint_is_premium(client, db):
    user = get_user_model().objects.create_user("p", "p@example.com", "pw-123456789")
    client.force_login(user)
    body = {"text": PROGRAM, "doc": json.dumps(ACADEMIC_SAMPLE)}
    assert client.post("/tailor/program/", body).status_code == 403
    with premium:
        r = client.post("/tailor/program/", body)
    assert r.status_code == 200
    assert "topics" in r.json() and "advice" in r.json()
