"""Buying Premium, from the button to the unlocked feature, and every way it can go wrong."""
import base64
import hashlib
import hmac
import json
import time
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone

from apps.billing.models import Purchase
from apps.documents.plans import is_premium

SECRET = "whsec_" + base64.b64encode(b"a-test-key-of-some-length").decode()


@pytest.fixture(autouse=True)
def shop(settings):
    cache.clear()
    settings.PAYMENTS_OPEN = True
    settings.BKASH_NUMBER = "01700000000"
    settings.BKASH_PROVISIONAL_HOURS = 24
    settings.POLAR_WEBHOOK_SECRET = SECRET
    settings.POLAR_PRODUCTS = {("high", "month"): ("https://buy.polar.sh/hm", "prod_hm"),
                               ("high", "year"): ("https://buy.polar.sh/hy", "prod_hy")}
    settings.OWNER_EMAIL = "owner@example.com"
    settings.TELEGRAM_BOT_TOKEN = ""
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("b", "buyer@example.com", "pw-123456789")


def fresh(user):
    return get_user_model().objects.get(pk=user.pk)


def bkash(client, trx="CLO7X9K2QP", payer="01711221234", plan="month"):
    return client.post(f"/premium/buy/{plan}/", {"region": "bd", "trx": trx, "payer": payer})


def send(client, event, *, key=b"a-test-key-of-some-length", when=None, msg="msg_1"):
    body, stamp = json.dumps(event).encode(), str(int(when or time.time()))
    sig = base64.b64encode(hmac.new(key, f"{msg}.{stamp}.".encode() + body, hashlib.sha256).digest()).decode()
    return client.post("/premium/webhooks/polar/", body, content_type="application/json", headers={
        "webhook-id": msg, "webhook-timestamp": stamp, "webhook-signature": f"v1,{sig}"})


def paid(order="ord_1", product="prod_hm", reference=None, email="someone@else.com"):
    return {"type": "order.paid", "data": {"id": order, "product_id": product, "status": "paid",
                                           "metadata": {"reference_id": reference} if reference else {}, "customer": {"email": email}}}


# ----- bKash -----

def test_buying_needs_an_account(client, db):
    r = client.get("/premium/buy/month/?region=bd")
    assert r.status_code == 302 and r["Location"].startswith("/accounts/signup/?next=%2Fpremium%2Fbuy%2Fmonth")


def test_bkash_from_payment_to_premium(client, user, mailoutbox):
    client.force_login(user)
    page = client.get("/premium/buy/month/?region=bd").content.decode()
    assert "01700000000" in page and "৳99" in page
    assert bkash(client, trx=" clo7x9 k2qp ").status_code == 302
    p = Purchase.objects.get()
    assert (p.reference, p.payer, p.status, p.amount) == ("CLO7X9K2QP", "1234", "waiting", "৳99")
    assert is_premium(fresh(user))  # let in while the owner checks
    assert "CLO7X9K2QP" in mailoutbox[0].body
    assert p.approve() and not p.approve()  # approving twice counts once
    sub = fresh(user).subscription
    assert 29 <= sub.days_left <= 30 and sub.provisional_until is None
    assert "Premium is on" in client.get("/premium/").content.decode()


@pytest.mark.parametrize("trx,payer", [("short", "1234"), ("CLO7X9K2QP!", "1234"), ("CLO7X9K2QP", "12")])
def test_bkash_typos_are_explained(client, user, trx, payer):
    client.force_login(user)
    r = bkash(client, trx, payer)
    assert r.status_code == 400 and 'role="alert"' in r.content.decode() and not Purchase.objects.exists()


def test_a_trxid_works_once(client, user, db):
    client.force_login(user)
    bkash(client)
    other = get_user_model().objects.create_user("c", "c@example.com", "pw-123456789")
    client.force_login(other)
    r = bkash(client)
    assert r.status_code == 400 and "already been sent" in r.content.decode() and not is_premium(fresh(other))


def test_made_up_trxids_get_one_day_at_most(client, user):
    client.force_login(user)
    bkash(client)
    Purchase.objects.get().reject()
    assert not is_premium(fresh(user))
    bkash(client, trx="AAAAAAAAAA")
    assert not is_premium(fresh(user))


def test_a_second_pass_adds_to_the_first(client, user):
    client.force_login(user)
    for trx, plan in (("AAAAAAAAA1", "month"), ("AAAAAAAAA2", "year")):
        bkash(client, trx=trx, plan=plan)
        Purchase.objects.get(reference=trx).approve()
    assert 393 <= fresh(user).subscription.days_left <= 395


def test_a_pass_ends(user):
    p = Purchase.objects.create(user=user, plan="month", region="bd", days=30, amount="৳99", method="bkash", reference="X")
    p.approve()
    sub = fresh(user).subscription
    sub.premium_until = timezone.now() - timedelta(seconds=1)
    sub.save()
    assert not is_premium(fresh(user))


def test_nothing_is_sold_while_payments_are_closed(client, user, settings):
    settings.PAYMENTS_OPEN = False
    client.force_login(user)
    assert bkash(client).status_code == 302 and not Purchase.objects.exists()


def test_owner_approves_in_the_admin(client, user):
    p = Purchase.objects.create(user=user, plan="month", region="bd", days=30, amount="৳99", method="bkash",
                                reference="CLO7X9K2QP", status="waiting")
    client.force_login(get_user_model().objects.create_superuser("o", "o@example.com", "pw-123456789"))
    r = client.post("/admin/billing/purchase/", {"action": "approve", "_selected_action": [str(p.pk)]}, follow=True)
    assert "1 approved" in r.content.decode() and is_premium(fresh(user))


# ----- cards, through Polar -----

def test_card_checkout_and_webhook(client, user, mailoutbox):
    client.force_login(user)
    assert client.get("/premium/buy/month/?region=high").status_code == 200 and not Purchase.objects.exists()
    r = client.post("/premium/buy/month/", {"region": "high"})
    p = Purchase.objects.get()
    assert r["Location"] == f"https://buy.polar.sh/hm?reference_id={p.pk}" and not is_premium(fresh(user))
    client.logout()
    for _ in range(2):  # Polar may send it twice
        assert send(client, paid(reference=str(p.pk))).status_code == 204
    assert 29 <= fresh(user).subscription.days_left <= 30 and Purchase.objects.count() == 1
    assert "sale" in mailoutbox[0].subject


def test_the_pass_is_the_one_that_was_paid_for(client, user):
    """Starting a year's checkout and paying the 30-day link gives 30 days."""
    client.force_login(user)
    client.post("/premium/buy/year/", {"region": "high"})
    send(client, paid(product="prod_hm", reference=str(Purchase.objects.get().pk)))
    assert fresh(user).subscription.days_left <= 30


def test_old_style_polar_secret_works(client, user):
    r = send(client, paid(email="BUYER@example.com"), key=SECRET.encode())
    assert r.status_code == 204 and is_premium(fresh(user))


def test_bad_webhooks_are_refused(client, user):
    assert send(client, paid(email=user.email), key=b"wrong").status_code == 403
    assert send(client, paid(email=user.email), when=time.time() - 3600).status_code == 403
    assert client.post("/premium/webhooks/polar/", "{}", content_type="application/json").status_code == 403
    assert not Purchase.objects.exists()


def test_a_payment_without_an_account_waits_for_the_owner(client, db, mailoutbox):
    send(client, paid(reference="not-a-uuid"))
    p = Purchase.objects.get()
    assert p.status == "waiting" and p.user is None and "needs you" in mailoutbox[0].subject
    p.user = get_user_model().objects.create_user("late", "late@example.com", "pw-123456789")
    p.save()
    assert p.approve() and is_premium(p.user)


def test_unknown_product_unlocks_nothing(client, user):
    send(client, paid(product="prod_other", email=user.email))
    assert not Purchase.objects.exists() and not is_premium(fresh(user))


def test_refund_takes_the_days_back(client, user):
    send(client, paid(email=user.email))
    partial = {"type": "order.refunded", "data": {"id": "ord_1", "status": "partially_refunded"}}
    send(client, partial, msg="m2")
    assert is_premium(fresh(user))
    send(client, {"type": "order.refunded", "data": {"id": "ord_1", "status": "refunded"}}, msg="m3")
    assert not is_premium(fresh(user)) and Purchase.objects.get().status == "refunded"
