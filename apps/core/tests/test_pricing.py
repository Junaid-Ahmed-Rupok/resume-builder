"""Regional prices, plan limits on templates, and the template gallery."""
import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from apps.core.pricing import region_for_country
from apps.documents.plans import can_use_template, locked_templates
from apps.exports.samples import INDUSTRY_SAMPLE


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_regions():
    assert region_for_country("BD") == "bd"
    assert region_for_country("IN") == "low" and region_for_country("NG") == "low"
    assert region_for_country("US") == "high" and region_for_country("") == "high"


@pytest.mark.parametrize("headers,region", [({"HTTP_CF_IPCOUNTRY": "BD"}, "bd"), ({"HTTP_CF_IPCOUNTRY": "PK"}, "low"),
                                            ({"HTTP_ACCEPT_LANGUAGE": "en-GB"}, "high")])
def test_pricing_page_guesses_region(client, db, headers, region):
    html = client.get("/pricing/", **headers).content.decode()
    assert f"region: '{region}'" in html


def test_pricing_states_the_footer_and_every_price(client, db):
    html = client.get("/pricing/?region=bd").content.decode()
    assert "Made with" in html and "৳99" in html and "৳799" in html
    assert "$12" in html and "$99" in html and "$3" in html and "$25" in html


@override_settings(PAYMENTS_OPEN=False)
def test_go_premium_is_disabled_until_payments_open(client, db):
    assert "Payments open very soon" in client.get("/pricing/").content.decode()


def test_free_templates(db):
    from django.contrib.auth.models import AnonymousUser

    a = AnonymousUser()
    assert can_use_template(a, "modern") and can_use_template(a, "bd") and can_use_template(a, "academic")
    assert not can_use_template(a, "classic")
    assert locked_templates(a, ["modern", "classic", "minimal"]) == {"classic", "minimal"}


def test_export_refuses_premium_template_for_free_users(client, db):
    r = client.post("/export/", {"doc": json.dumps(INDUSTRY_SAMPLE), "template": "classic", "page_size": "A4"})
    assert r.status_code == 403 and "part of Premium" in r.content.decode()


@override_settings(PREMIUM_FOR_EVERYONE=True, DEBUG=True)
def test_premium_user_can_export_any_template(client, db):
    user = get_user_model().objects.create_user("p", "p@example.com", "pw-123456789")
    client.force_login(user)
    r = client.post("/export/", {"doc": json.dumps(INDUSTRY_SAMPLE), "template": "classic", "page_size": "A4"})
    assert r.status_code == 200 and "Your PDF is ready" in r.content.decode()


def test_template_gallery_marks_free_and_premium(client, db):
    html = client.get("/templates/").content.decode()
    assert html.count(">Free<") == 3 and html.count(">Premium<") == 4


@override_settings(PAYMENTS_OPEN=True, BKASH_NUMBER="01700000000", POLAR_PRODUCTS={}, POLAR_WEBHOOK_SECRET="")
def test_only_regions_that_can_pay_get_a_button(client, db):
    html = client.get("/pricing/?region=bd").content.decode()
    assert "/premium/buy/month/?region=bd" in html and "/premium/buy/month/?region=high" not in html
