import pytest
from django.urls import reverse

from apps.core.examples import BY_SLUG, EXAMPLES
from apps.documents.schema import clean_document

pytestmark = pytest.mark.django_db


def test_ten_examples_all_valid():
    assert len(EXAMPLES) == 10
    assert len({e["slug"] for e in EXAMPLES}) == 10
    for ex in EXAMPLES:
        clean_document(ex["doc"])


@pytest.mark.parametrize("slug", [e["slug"] for e in EXAMPLES])
def test_example_page_renders(client, slug):
    r = client.get(reverse("example", args=[slug]))
    assert r.status_code == 200
    assert BY_SLUG[slug]["title"] in r.content.decode()


def test_unknown_example_404(client):
    assert client.get("/examples/nope/").status_code == 404


def test_examples_index_lists_all(client):
    html = client.get(reverse("examples")).content.decode()
    for ex in EXAMPLES:
        assert reverse("example", args=[ex["slug"]]) in html


def test_editor_loads_example(client):
    r = client.get("/editor/?example=teacher-resume")
    assert r.status_code == 200
    bullet = BY_SLUG["teacher-resume"]["doc"]["experience"][0]["bullets"][0]
    assert bullet[:30] in r.content.decode()


@pytest.mark.parametrize("name", ["tools", "tool_match", "tool_keywords", "tool_bibtex", "why", "privacy", "terms"])
def test_public_pages(client, name):
    assert client.get(reverse(name)).status_code == 200


def test_match_checker(client):
    r = client.post(reverse("tool_match"), {
        "resume": "Built a Django REST API.\nAdded PostgreSQL indexes.",
        "jd": "Required: Python, Django and PostgreSQL.",
    }, HTTP_HX_REQUEST="true")
    html = r.content.decode()
    assert r.status_code == 200
    assert "Django" in html and "Python" in html


def test_match_checker_rejects_huge_input(client):
    r = client.post(reverse("tool_match"), {"resume": "x" * 30000, "jd": "Required: Python."}, HTTP_HX_REQUEST="true")
    assert r.status_code in (200, 400)
    assert "Python" not in r.content.decode() or r.status_code == 400


def test_keyword_finder(client):
    r = client.post(reverse("tool_keywords"), {"jd": "Required: SQL and Power BI. Nice to have: Python."},
                    HTTP_HX_REQUEST="true")
    html = r.content.decode()
    assert "Power BI" in html and "nice to have" in html.lower()


def test_sitemap_and_robots(client):
    xml = client.get("/sitemap.xml").content.decode()
    assert "<urlset" in xml
    for ex in EXAMPLES:
        assert f"/examples/{ex['slug']}/" in xml
    assert "/tools/resume-match-checker/" in xml
    robots = client.get("/robots.txt").content.decode()
    assert "Sitemap:" in robots and "Disallow: /editor/" in robots
