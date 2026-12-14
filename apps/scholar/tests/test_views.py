"""Publication demo, Premium-only import, and ORCID with a fake network."""
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from apps.scholar import orcid

BIB = ("@article{a, author={Jahan, Nusrat and Roy, Amit}, title={Flood maps from radar}, "
       "journal={Remote Sensing}, year={2024}, volume={16}, pages={1--12}, doi={10.3390/rs1}}")
premium = override_settings(PREMIUM_FOR_EVERYONE=True, DEBUG=True)


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("n", "n@example.com", "pw-123456789")


def test_demo_formats_without_an_account(client, db):
    r = client.post("/publications/format/", {"bibtex": BIB, "style": "apa", "me": "Jahan, N."})
    assert r.status_code == 200
    html = r.content.decode()
    assert '<strong class="me">Jahan, N.</strong>' in html
    assert "https://doi.org/10.3390/rs1" in html


def test_demo_escapes_html(client, db):
    bad = BIB.replace("Flood maps from radar", "<script>alert(1)</script>")
    html = client.post("/publications/format/", {"bibtex": bad}).content.decode()
    assert "<script>alert" not in html


def test_demo_is_rate_limited(client, db):
    codes = {client.post("/publications/format/", {"bibtex": BIB}).status_code for _ in range(70)}
    assert 429 in codes


def test_import_needs_an_account_and_premium(client, user):
    assert client.post("/publications/import/bibtex/", {"bibtex": BIB}).status_code == 403
    client.force_login(user)
    r = client.post("/publications/import/bibtex/", {"bibtex": BIB})
    assert r.status_code == 403 and r.json()["premium"] is True


@premium
def test_premium_import_bibtex(client, user):
    client.force_login(user)
    r = client.post("/publications/import/bibtex/", {"bibtex": BIB})
    assert r.status_code == 200
    pub = r.json()["publications"][0]
    assert pub["title"] == "Flood maps from radar" and pub["kind"] == "journal"


@premium
def test_premium_import_bibtex_file_size_limit(client, user):
    from django.core.files.uploadedfile import SimpleUploadedFile

    client.force_login(user)
    big = SimpleUploadedFile("big.bib", b"%" * 300_000)
    r = client.post("/publications/import/bibtex/", {"file": big})
    assert r.status_code == 200
    assert r.json()["publications"] == [] and r.json()["warnings"]


def test_orcid_checksum():
    assert orcid.normalise_orcid("https://orcid.org/0000-0002-1825-0097") == "0000-0002-1825-0097"
    with pytest.raises(orcid.OrcidError):
        orcid.normalise_orcid("0000-0002-1825-0098")


class FakeResponse:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def fake_session(responses):
    s = mock.Mock()
    s.get.side_effect = [FakeResponse(*r) for r in responses]
    return s


def test_orcid_fetch_uses_bibtex_and_caches(db):
    works = {"group": [{"work-summary": [{"put-code": 11}]}]}
    bulk = {"bulk": [{"work": {"type": "journal-article", "citation": {"citation-type": "bibtex",
                                                                         "citation-value": BIB}}}]}
    s = fake_session([(200, works), (200, bulk)])
    pubs = orcid.fetch_publications("0000-0002-1825-0097", session=s)
    assert pubs[0]["title"] == "Flood maps from radar"
    # Second call is served from the cache: no new requests.
    again = orcid.fetch_publications("0000-0002-1825-0097", session=fake_session([]))
    assert again == pubs


def test_orcid_not_found(db):
    with pytest.raises(orcid.OrcidError, match="couldn't find"):
        orcid.fetch_publications("0000-0002-1825-0097", session=fake_session([(404, {})]))


@premium
def test_import_orcid_view_reports_errors(client, user):
    client.force_login(user)
    with mock.patch("apps.scholar.views.fetch_publications", side_effect=orcid.OrcidError("nope")):
        r = client.post("/publications/import/orcid/", {"orcid": "0000-0002-1825-0097"})
    assert r.status_code == 400 and r.json()["error"] == "nope"
