import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse

from apps.documents.models import Document
from apps.exports.models import ExportJob
from apps.exports.samples import INDUSTRY_SAMPLE
from apps.jobs.letters import draft
from apps.jobs.models import CoverLetter, Job
from apps.jobs.views import letter_document

JD = ("Junior Python Developer at Pathao. Required: Python, Django, PostgreSQL and REST APIs. "
      "Nice to have: Docker and AWS. You will build backend services with a small team.")


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("ayesha", "a@example.com", "pw-123456789")


@pytest.fixture
def other(db):
    return get_user_model().objects.create_user("bob", "b@example.com", "pw-123456789")


@pytest.fixture
def base_doc(user):
    return Document.objects.create(owner=user, title="My resume", doc_type="industry", template="modern",
                                   data=INDUSTRY_SAMPLE)


premium = override_settings(PREMIUM_FOR_EVERYONE=True, DEBUG=True)


# ---------------------------------------------------------------- tailoring endpoint

def test_analyze_returns_keywords_and_suggestions(client, db):
    r = client.post(reverse("tailoring:analyze"), {"jd": JD, "doc": json.dumps(INDUSTRY_SAMPLE)})
    assert r.status_code == 200
    data = r.json()
    assert 0 <= data["score"] <= 100
    labels = {k["label"] for k in data["keywords"]}
    assert {"Python", "Django"} <= labels
    for s in data["suggestions"]:
        assert s["path"] and s["where"] and "suggested" in s


def test_analyze_rejects_bad_input(client, db):
    assert client.post(reverse("tailoring:analyze"), {"jd": "", "doc": "{}"}).status_code == 400
    assert client.post(reverse("tailoring:analyze"), {"jd": JD, "doc": "not json"}).status_code == 400
    assert client.get(reverse("tailoring:analyze")).status_code == 405


@override_settings(RATELIMIT_TAILOR="2/m")
def test_analyze_is_rate_limited(client, db):
    codes = [client.post(reverse("tailoring:analyze"), {"jd": JD, "doc": json.dumps(INDUSTRY_SAMPLE)}).status_code
             for _ in range(4)]
    assert codes[:2] == [200, 200] and 429 in codes[2:]


# ---------------------------------------------------------------- versions

def test_free_user_cannot_save_versions(client, user, base_doc):
    client.force_login(user)
    r = client.post(reverse("documents:save_version", args=[base_doc.pk]),
                    {"doc": json.dumps(INDUSTRY_SAMPLE), "title": "Pathao"})
    assert r.status_code == 403
    assert Document.objects.count() == 1


@premium
def test_premium_save_version_links_a_job(client, user, base_doc):
    client.force_login(user)
    r = client.post(reverse("documents:save_version", args=[base_doc.pk]),
                    {"doc": json.dumps(INDUSTRY_SAMPLE), "title": "Pathao", "role": "Junior Python Developer",
                     "company": "Pathao", "jd": JD, "template": "classic", "page_size": "Letter"})
    assert r.status_code == 200, r.content
    version = Document.objects.get(parent=base_doc)
    job = Job.objects.get(owner=user)
    assert job.document == version and job.description == JD
    assert version.template == "classic"
    assert r.json()["url"].endswith(f"?job={job.pk}")
    assert base_doc.family()[0] == base_doc and version in base_doc.family()


@premium
def test_cannot_version_someone_elses_document(client, other, base_doc):
    client.force_login(other)
    r = client.post(reverse("documents:save_version", args=[base_doc.pk]), {"doc": json.dumps(INDUSTRY_SAMPLE)})
    assert r.status_code == 404


# ---------------------------------------------------------------- tracker

def test_tracker_needs_sign_in(client, db):
    r = client.get(reverse("jobs:list"))
    assert r.status_code == 302 and "login" in r["Location"]


def test_add_edit_move_delete_job(client, user):
    client.force_login(user)
    assert "No jobs yet" in client.get(reverse("jobs:list")).content.decode()
    r = client.post(reverse("jobs:new"), {"role": "Data Analyst", "company": "bKash", "status": "saved",
                                          "description": JD})
    assert r.status_code == 302
    job = Job.objects.get()
    page = client.get(reverse("jobs:list")).content.decode()
    assert "Data Analyst" in page and "1 of 5 jobs" in page
    r = client.post(reverse("jobs:status", args=[job.pk]), {"status": "interview"}, HTTP_HX_REQUEST="true")
    assert r.status_code == 200 and 'id="job-' in r.content.decode()
    job.refresh_from_db()
    assert job.status == "interview"
    client.post(reverse("jobs:status", args=[job.pk]), {"status": "hacked"})
    job.refresh_from_db()
    assert job.status == "interview"
    client.post(reverse("jobs:edit", args=[job.pk]), {"role": "Senior Data Analyst", "status": "applied"})
    job.refresh_from_db()
    assert job.role == "Senior Data Analyst"
    client.post(reverse("jobs:delete", args=[job.pk]))
    assert not Job.objects.exists()


def test_free_plan_tracks_five_jobs(client, user):
    client.force_login(user)
    for i in range(5):
        Job.objects.create(owner=user, role=f"Role {i}")
    r = client.post(reverse("jobs:new"), {"role": "Sixth", "status": "saved"})
    assert r.status_code == 302 and Job.objects.count() == 5
    assert "Track more jobs with Premium" in client.get(reverse("jobs:list")).content.decode()


def test_jobs_are_private(client, user, other):
    job = Job.objects.create(owner=user, role="Mine")
    client.force_login(other)
    assert client.get(reverse("jobs:edit", args=[job.pk])).status_code == 404
    assert client.post(reverse("jobs:status", args=[job.pk]), {"status": "offer"}).status_code == 404
    assert client.post(reverse("jobs:delete", args=[job.pk])).status_code == 404
    assert client.post(reverse("jobs:tailor", args=[job.pk])).status_code == 404
    assert "Mine" not in client.get(reverse("jobs:list")).content.decode()


def test_job_form_only_offers_own_documents(client, user, other):
    Document.objects.create(owner=other, title="Bob's secret resume", data={})
    client.force_login(user)
    assert "secret" not in client.get(reverse("jobs:new")).content.decode()


@premium
def test_tailor_for_job_makes_a_linked_version(client, user, base_doc):
    job = Job.objects.create(owner=user, role="Junior Python Developer", company="Pathao", description=JD)
    client.force_login(user)
    r = client.post(reverse("jobs:tailor", args=[job.pk]))
    version = Document.objects.get(parent=base_doc)
    assert r["Location"] == reverse("documents:edit", args=[version.pk]) + f"?job={job.pk}"
    job.refresh_from_db()
    assert job.document == version
    page = client.get(r["Location"]).content.decode()
    assert "Pathao" in page  # job post is loaded into the tailor panel


def test_free_tailor_for_job_opens_the_one_resume(client, user, base_doc):
    job = Job.objects.create(owner=user, role="Analyst", description=JD)
    client.force_login(user)
    r = client.post(reverse("jobs:tailor", args=[job.pk]))
    assert r["Location"] == reverse("documents:edit", args=[base_doc.pk]) + f"?job={job.pk}"
    assert Document.objects.count() == 1


def test_tailor_without_a_resume_goes_to_the_editor(client, user):
    job = Job.objects.create(owner=user, role="Analyst")
    client.force_login(user)
    assert client.post(reverse("jobs:tailor", args=[job.pk]))["Location"] == reverse("documents:editor")


# ---------------------------------------------------------------- cover letters

def test_draft_invents_nothing():
    d = draft("direct", role="", company="", skills=[], doc=None)
    assert "[job title]" in d["body"] and "[company]" in d["body"] and "[Your name]" == d["name"]
    d = draft("story", role="Analyst", company="bKash", skills=["SQL", "Python", "Excel", "Tableau"],
              doc=INDUSTRY_SAMPLE)
    assert "SQL, Python and Excel" in d["body"] and "Tableau" not in d["body"]
    assert "bKash" in d["recipient"]


def test_cover_letters_are_premium(client, user):
    client.force_login(user)
    assert "part of Premium" in client.get(reverse("jobs:letters")).content.decode()
    r = client.post(reverse("jobs:letter_new"), {"style": "direct"})
    assert r.status_code == 302 and r["Location"] == "/pricing/"
    assert not CoverLetter.objects.exists()


@premium
def test_cover_letter_from_job_uses_matched_skills(client, user, base_doc):
    job = Job.objects.create(owner=user, role="Junior Python Developer", company="Pathao", description=JD,
                             document=base_doc)
    client.force_login(user)
    r = client.post(reverse("jobs:letter_new"), {"job": job.pk, "style": "nonsense"})
    letter = CoverLetter.objects.get()
    assert r["Location"] == reverse("jobs:letter_edit", args=[letter.pk])
    assert letter.style == "direct" and letter.job == job
    assert "Junior Python Developer" in letter.body and "Pathao" in letter.body
    assert "Python" in letter.body
    page = client.get(r["Location"]).content.decode()
    assert "square brackets" in page


@premium
def test_cover_letter_edit_and_pdf(client, user, base_doc):
    letter = CoverLetter.objects.create(owner=user, title="Pathao", body="First paragraph.\n\nSecond one.")
    client.force_login(user)
    client.post(reverse("jobs:letter_edit", args=[letter.pk]),
                {"title": "Pathao", "recipient": "Hiring team", "greeting": "Dear team,",
                 "body": "Hello.\n\nThanks.", "closing": "Best,"})
    letter.refresh_from_db()
    assert letter.greeting == "Dear team,"
    doc = letter_document(letter)
    assert doc["letter"]["paragraphs"] == ["Hello.", "Thanks."]
    assert doc["basics"]["name"] == INDUSTRY_SAMPLE["basics"]["name"]
    r = client.post(reverse("jobs:letter_pdf", args=[letter.pk]), {"page_size": "A4"})
    assert r.status_code == 200
    job = ExportJob.objects.get()
    assert job.status == "done", job.error
    assert job.template == "letter" and job.owner == user
    dl = client.get(reverse("documents:export_download", args=[job.pk]))
    assert dl.status_code == 200 and b"".join(dl.streaming_content)[:4] == b"%PDF"


@premium
def test_cover_letters_are_private(client, user, other):
    letter = CoverLetter.objects.create(owner=user, title="Mine", body="x")
    client.force_login(other)
    assert client.get(reverse("jobs:letter_edit", args=[letter.pk])).status_code == 404
    assert client.post(reverse("jobs:letter_pdf", args=[letter.pk])).status_code == 404
    assert client.post(reverse("jobs:letter_delete", args=[letter.pk])).status_code == 404
