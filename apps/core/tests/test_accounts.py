"""Landing page, sign-up, dashboard, claiming browser work, account deletion and Bangla."""
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse

from apps.documents.localize import date_text, heading
from apps.documents.models import Document
from apps.exports.samples import INDUSTRY_SAMPLE
from apps.jobs.models import Job


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("ayesha", "a@example.com", "pw-123456789")


def test_landing_has_live_demos(client, db):
    html = client.get("/").content.decode()
    assert 'id="demo-out"' in html and 'id="bib-out"' in html
    assert reverse("tailoring:demo") in html and reverse("scholar:demo") in html


def test_signup_with_email_lands_on_dashboard(client, db):
    r = client.post("/accounts/signup/", {"email": "new@example.com", "password1": "a-Long-pass-998",
                                          "password2": "a-Long-pass-998"})
    assert r.status_code == 302 and r["Location"] == "/dashboard/"
    assert client.get("/dashboard/").status_code == 200


def test_signup_page_has_no_google_button_without_keys(client, db):
    assert "Continue with" not in client.get("/accounts/login/").content.decode()


def test_dashboard_needs_sign_in(client, db):
    assert client.get("/dashboard/").status_code == 302


def test_editor_offers_cloud_save_to_visitors(client, db):
    html = client.get("/editor/").content.decode()
    assert "Save to the cloud" in html and "claim%3D1" in html


def test_claim_saves_browser_work(client, user):
    client.force_login(user)
    r = client.post(reverse("documents:claim"), {"doc": json.dumps(INDUSTRY_SAMPLE), "template": "modern"})
    assert r.status_code == 200
    doc = Document.objects.get(owner=user)
    assert doc.title.endswith("Resume")
    # Free plan keeps one: a second claim opens the first instead.
    r = client.post(reverse("documents:claim"), {"doc": json.dumps(INDUSTRY_SAMPLE)})
    assert r.status_code == 409 and str(doc.pk) in r.json()["url"]


def test_editor_opens_saved_document(client, user):
    doc = Document.objects.create(owner=user, title="Mine", doc_type="industry", data=INDUSTRY_SAMPLE)
    client.force_login(user)
    r = client.get("/editor/")
    assert r.status_code == 302 and str(doc.pk) in r["Location"]
    assert client.get("/editor/?new=1").status_code == 200


def test_delete_document_and_its_versions(client, user):
    doc = Document.objects.create(owner=user, title="Mine", doc_type="industry", data=INDUSTRY_SAMPLE)
    doc.make_version("For Pathao")
    client.force_login(user)
    client.post(reverse("documents:delete", args=[doc.pk]))
    assert not Document.objects.filter(owner=user).exists()


def test_cannot_delete_someone_elses_document(client, user):
    other = get_user_model().objects.create_user("bob", "b@example.com", "pw-123456789")
    doc = Document.objects.create(owner=other, title="Bob's", doc_type="industry", data=INDUSTRY_SAMPLE)
    client.force_login(user)
    assert client.post(reverse("documents:delete", args=[doc.pk])).status_code == 404
    assert Document.objects.filter(pk=doc.pk).exists()


def test_delete_account_needs_matching_email(client, user):
    Document.objects.create(owner=user, title="Mine", doc_type="industry", data=INDUSTRY_SAMPLE)
    Job.objects.create(owner=user, role="Analyst", company="Northwind")
    client.force_login(user)
    r = client.post("/accounts/delete/", {"confirm": "wrong@example.com"})
    assert r.status_code == 200 and get_user_model().objects.filter(pk=user.pk).exists()
    r = client.post("/accounts/delete/", {"confirm": "A@Example.com"})
    assert r.status_code == 302
    assert not get_user_model().objects.filter(pk=user.pk).exists()
    assert not Document.objects.exists() and not Job.objects.exists()


def test_bangla_interface(client, db):
    client.post("/i18n/setlang/", {"language": "bn", "next": "/"})
    html = client.get("/").content.decode()
    assert "কাজের গল্প" in html and 'lang="bn"' in html


def test_bangla_dates_and_headings():
    assert date_text("Mar 2023 – Present", "bn") == "মার্চ ২০২৩ – বর্তমান"
    assert date_text("Summer school", "bn") == "Summer school"
    assert date_text("২০২০", "en") == "2020"
    assert heading("Skills", "bn") == "দক্ষতা" and heading("Skills", "en") == "Skills"


@pytest.mark.parametrize("url", ["/accounts/signup/", "/accounts/login/", "/accounts/password/reset/"])
def test_account_pages_have_the_site_around_them(client, db, url):
    html = client.get(url).content.decode()
    assert '<main id="main">' in html and 'aria-label="Main"' in html and "never need an account" in html
