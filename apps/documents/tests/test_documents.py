import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse

from apps.documents.models import Document
from apps.documents.schema import blank_document, clean_document, safe_url, upgrade
from apps.exports.models import ExportJob
from apps.exports.samples import ACADEMIC_SAMPLE, INDUSTRY_SAMPLE


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


# ---------------------------------------------------------------- schema

def test_samples_survive_cleaning_unchanged_in_substance():
    for sample in (INDUSTRY_SAMPLE, ACADEMIC_SAMPLE):
        out = clean_document(sample)
        assert out["basics"]["name"] == sample["basics"]["name"]
        for key in ("experience", "education", "publications", "skills"):
            if key in sample:
                assert len(out[key]) == len(sample[key])


def test_clean_drops_unknown_keys_and_bad_types():
    raw = {"schema_version": 1, "doc_type": "industry", "evil": "<script>", "basics": {"name": "A", "x": 1},
           "experience": [{"role": "R", "bullets": ["a", 5, {"x": 1}, ""], "hack": "y"}, "not a dict"],
           "skills": "nope"}
    out = clean_document(raw)
    assert "evil" not in out and "x" not in out["basics"]
    assert out["experience"] == [{"role": "R", "company": "", "location": "", "start": "", "end": "",
                                  "bullets": ["a", "5"]}]
    assert out["skills"] == []


def test_clean_caps_sizes():
    raw = {"doc_type": "industry", "basics": {"name": "x" * 5000},
           "experience": [{"role": "r", "bullets": ["b"] * 500}] * 500}
    out = clean_document(raw)
    assert len(out["basics"]["name"]) == 120
    assert len(out["experience"]) == 60
    assert len(out["experience"][0]["bullets"]) == 40


@pytest.mark.parametrize("value, expected", [
    ("https://example.com/a", "https://example.com/a"),
    ("linkedin.com/in/x", "https://linkedin.com/in/x"),
    ("mailto:a@b.co", "mailto:a@b.co"),
    ("javascript:alert(1)", ""),
    ("JAVASCRIPT:alert(1)", ""),
    ("data:text/html,hi", ""),
    ("https://ex.com/\"onmouseover=", ""),
    ("", ""),
])
def test_safe_url(value, expected):
    assert safe_url(value) == expected


def test_links_with_bad_urls_are_dropped():
    out = clean_document({"doc_type": "industry", "basics": {"links": [
        {"label": "x", "url": "javascript:alert(1)"}, {"label": "", "url": "github.com/me"}]}})
    assert out["basics"]["links"] == [{"label": "github.com/me", "url": "https://github.com/me"}]


def test_upgrade_from_version_0():
    old = {"basics": {"name": "A"}, "work": [{"role": "Dev"}], "skills": "SQL, Python , "}
    new = upgrade(old)
    assert new["schema_version"] == 1 and new["experience"] == [{"role": "Dev"}] and "work" not in new
    assert new["skills"] == [{"group": "Skills", "items": ["SQL", "Python"]}]
    assert clean_document(old)["experience"][0]["role"] == "Dev"


def test_upgrade_refuses_newer_versions():
    with pytest.raises(ValueError):
        upgrade({"schema_version": 99})


def test_blank_documents_render():
    from apps.exports.pdf import render_document_html
    for t, key in (("industry", "modern"), ("industry", "bd"), ("academic", "academic")):
        html = render_document_html(key, clean_document(blank_document(t)))
        assert "<article" in html


def test_publication_me_index_is_validated():
    pub = {"kind": "journal", "title": "T", "authors": ["A, B.", "C, D."], "me": 7}
    out = clean_document({"doc_type": "academic", "publications": [pub, {**pub, "me": 1}, {**pub, "me": True}]})
    assert "me" not in out["publications"][0] and out["publications"][1]["me"] == 1
    assert "me" not in out["publications"][2]


# ---------------------------------------------------------------- editor and preview

@pytest.mark.django_db
def test_editor_page_loads_with_sample_and_sets_browser_cookie(client):
    r = client.get(reverse("documents:editor"))
    assert r.status_code == 200
    assert "sl_anon" in r.cookies
    config = json.loads(r.content.decode().split('id="editor-config" type="application/json">')[1].split("</script>")[0])
    assert config["sample"]["basics"]["name"] == "Ayesha Rahman"
    assert config["schemaVersion"] == 1 and config["documentId"] is None
    r = client.get(reverse("documents:editor") + "?type=academic")
    assert b"Academic CV editor" in r.content


def _post_preview(client, doc, **extra):
    return client.post(reverse("documents:preview"), {"doc": json.dumps(doc), "template": "modern",
                                                       "page_size": "A4", **extra})


@pytest.mark.django_db
def test_preview_renders_partial_without_database_writes(client, django_assert_num_queries):
    with django_assert_num_queries(0):
        r = _post_preview(client, INDUSTRY_SAMPLE)
    body = r.content.decode()
    assert r.status_code == 200
    assert "<html" not in body and "Ayesha Rahman" in body and "preview-sheet--a4" in body
    assert "Made with" in body


@pytest.mark.django_db
def test_preview_never_calls_weasyprint(client, monkeypatch):
    import apps.exports.pdf as pdf

    def boom(*a, **k):
        raise AssertionError("WeasyPrint called from the preview")

    monkeypatch.setattr(pdf, "html_to_pdf", boom)
    monkeypatch.setattr(pdf, "html_to_document", boom)
    assert _post_preview(client, INDUSTRY_SAMPLE).status_code == 200


@pytest.mark.django_db
def test_preview_escapes_user_text(client):
    doc = {**INDUSTRY_SAMPLE, "basics": {**INDUSTRY_SAMPLE["basics"], "name": "<script>alert(1)</script>",
                                         "links": [{"label": "x", "url": "javascript:alert(1)"}]}}
    body = _post_preview(client, doc).content.decode()
    assert "<script>alert(1)" not in body and "&lt;script&gt;" in body and "javascript:" not in body


@pytest.mark.django_db
def test_preview_bad_input(client):
    r = client.post(reverse("documents:preview"), {"doc": "{not json"})
    assert r.status_code == 400 and b"wasn" in r.content
    r = _post_preview(client, {"schema_version": 5})
    assert r.status_code == 400 and b"newer version" in r.content
    with override_settings(MAX_DOC_BYTES=100):
        assert _post_preview(client, INDUSTRY_SAMPLE).status_code == 413
    assert client.get(reverse("documents:preview")).status_code == 405


@pytest.mark.django_db
def test_preview_unknown_template_falls_back(client):
    r = _post_preview(client, INDUSTRY_SAMPLE, template="academic")
    assert r.status_code == 200 and b"doc--modern" in r.content


@pytest.mark.django_db
@override_settings(RATELIMIT_ANON_SESSION="3/m", RATELIMIT_ANON_IP="1000/m")
def test_preview_is_rate_limited_per_browser(client):
    client.cookies["sl_anon"] = "a" * 32
    codes = [_post_preview(client, INDUSTRY_SAMPLE).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    client.cookies["sl_anon"] = "b" * 32  # another browser is not affected
    assert _post_preview(client, INDUSTRY_SAMPLE).status_code == 200


@pytest.mark.django_db
@override_settings(RATELIMIT_ANON_SESSION="1000/m", RATELIMIT_ANON_IP="2/m")
def test_preview_is_rate_limited_per_ip(client):
    codes = []
    for i in range(3):
        client.cookies["sl_anon"] = str(i) * 32
        codes.append(_post_preview(client, INDUSTRY_SAMPLE).status_code)
    assert codes == [200, 200, 429]


# ---------------------------------------------------------------- export

@pytest.mark.django_db
@override_settings(HUEY={"huey_class": "huey.MemoryHuey", "immediate": True}, MEDIA_ROOT="/tmp/sl-test-media")
def test_anonymous_export_flow(client, settings):
    from huey.contrib.djhuey import HUEY
    HUEY.immediate = True
    r = client.post(reverse("documents:export"), {"doc": json.dumps(INDUSTRY_SAMPLE), "template": "modern",
                                                   "page_size": "Letter"})
    assert r.status_code == 200 and b"Your PDF is ready" in r.content
    job = ExportJob.objects.get()
    assert job.status == "done" and job.doc == {} and job.owner is None and len(job.owner_key) == 32
    assert job.filename == "ayesha-rahman-resume.pdf" and job.page_size == "Letter"
    client.cookies["sl_anon"] = job.owner_key
    dl = client.get(reverse("documents:export_download", args=[job.pk]))
    assert dl.status_code == 200 and dl["Content-Type"] == "application/pdf"
    assert b"".join(dl.streaming_content).startswith(b"%PDF")
    # Another browser can't see or download it.
    client.cookies["sl_anon"] = "c" * 32
    assert client.get(reverse("documents:export_status", args=[job.pk])).status_code == 404
    assert client.get(reverse("documents:export_download", args=[job.pk])).status_code == 404


@pytest.mark.django_db
@override_settings(RATELIMIT_EXPORT="1/h", RATELIMIT_ANON_IP="1000/m")
def test_export_is_rate_limited(client, monkeypatch):
    import apps.documents.views as views
    monkeypatch.setattr(views, "run_export", lambda job_id: None)
    client.cookies["sl_anon"] = "d" * 32
    data = {"doc": json.dumps(INDUSTRY_SAMPLE), "template": "modern"}
    assert client.post(reverse("documents:export"), data).status_code == 200
    r = client.post(reverse("documents:export"), data)
    assert r.status_code == 429 and b"a lot of PDFs" in r.content


# ---------------------------------------------------------------- saving

@pytest.mark.django_db
def test_save_requires_owner(client):
    User = get_user_model()
    alice = User.objects.create_user("alice", "a@example.com", "pw-123456")
    bob = User.objects.create_user("bob", "b@example.com", "pw-123456")
    doc = Document.objects.create(owner=alice, data=INDUSTRY_SAMPLE)
    url = reverse("documents:save", args=[doc.pk])
    payload = {"doc": json.dumps({**INDUSTRY_SAMPLE, "basics": {"name": "Changed"}}), "template": "classic"}
    assert client.post(url, payload).status_code == 302  # login required
    client.force_login(bob)
    assert client.post(url, payload).status_code == 404
    assert client.get(reverse("documents:edit", args=[doc.pk])).status_code == 404
    client.force_login(alice)
    r = client.post(url, payload)
    assert r.status_code == 200 and r.json()["ok"]
    doc.refresh_from_db()
    assert doc.data["basics"]["name"] == "Changed" and doc.template == "classic"
    assert client.get(reverse("documents:edit", args=[doc.pk])).status_code == 200
    r = client.post(url, {"doc": json.dumps({"doc_type": "academic"})})
    assert r.status_code == 400
