"""Buying Premium: bKash (checked by hand) for Bangladesh, Polar checkout for cards elsewhere."""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.core.pricing import PLANS, PRICES, can_buy, detect_region, polar_product
from apps.documents.limits import limited

from .models import Purchase
from .notify import notify_owner
from .polar import verify

log = logging.getLogger(__name__)
TRX_RE = re.compile(r"^[A-Z0-9]{8,12}$")


@login_required
@require_GET
def account(request):
    """My Premium: what I have, until when, and what I paid."""
    return render(request, "billing/account.html", {
        "sub": getattr(request.user, "subscription", None),
        "purchases": request.user.purchases.exclude(status=Purchase.STARTED),
        "waiting": request.user.purchases.filter(status=Purchase.WAITING).exists(),
    })


@require_http_methods(["GET", "POST"])
def buy(request, plan):
    if plan not in PLANS:
        raise Http404
    if not request.user.is_authenticated:  # most buyers are new here, so offer sign-up; it links to sign-in
        return redirect(reverse("account_signup") + "?" + urlencode({"next": request.get_full_path()}))
    region = request.POST.get("region") or detect_region(request)
    if region not in PRICES or not can_buy(region, plan):
        messages.error(request, "That pass isn't on sale yet. Everything in Free works today.")
        return redirect(f"{reverse('pricing')}?region={region if region in PRICES else 'high'}")
    price = PRICES[region].amount(plan)
    common = {"user": request.user, "plan": plan, "region": region, "days": PLANS[plan]["days"], "amount": price}
    if region != "bd":
        if request.method != "POST":  # arriving back from sign-up: one more press, so a link can't start a checkout
            return render(request, "billing/card.html", {"plan": plan, "plan_info": PLANS[plan], "price": price,
                                                         "region": region})
        purchase = Purchase.objects.create(method=Purchase.POLAR, **common)
        link = polar_product(region, plan)["link"]
        return redirect(link + ("&" if "?" in link else "?") + urlencode({"reference_id": str(purchase.pk)}))

    ctx = {"plan": plan, "plan_info": PLANS[plan], "price": price, "number": settings.BKASH_NUMBER,
           "action": settings.BKASH_ACTION, "trx": "", "payer": "", "hours": settings.BKASH_PROVISIONAL_HOURS}
    if request.method == "POST":
        trx = re.sub(r"\s+", "", request.POST.get("trx", "")).upper()
        payer = re.sub(r"\D", "", request.POST.get("payer", ""))[-4:]
        ctx.update(trx=trx[:20], payer=payer)
        if limited(request, "buy", user_rate="10/h"):
            ctx["error"] = "Too many tries in an hour. Please wait a little and try again."
        elif not TRX_RE.match(trx):
            ctx["error"] = "Check the TrxID: it's the 10 letters and numbers in bKash's confirmation message."
        elif len(payer) != 4:
            ctx["error"] = "Type the last 4 digits of the bKash number you paid from."
        else:
            try:
                with transaction.atomic():
                    purchase = Purchase.objects.create(method=Purchase.BKASH, status=Purchase.WAITING, reference=trx,
                                                       payer=payer, **common)
            except IntegrityError:
                ctx["error"] = f"That TrxID has already been sent to us. If it's yours, email {settings.CONTACT_EMAIL}."
            else:
                purchase.start_provisional()
                notify_owner(f"{settings.SITE_NAME}: check a bKash payment of {price}",
                             f"TrxID {trx}, from a number ending {payer}, {PLANS[plan]['name']}.\nApprove it here: "
                             + request.build_absolute_uri(
                                 reverse("admin:billing_purchase_changelist") + "?status__exact=waiting"))
                return redirect("billing:account")
        return render(request, "billing/bkash.html", ctx, status=400)
    return render(request, "billing/bkash.html", ctx)


@csrf_exempt
@require_POST
def polar_webhook(request):
    if not verify(settings.POLAR_WEBHOOK_SECRET, request.headers, request.body):
        return HttpResponse("bad signature", status=403)
    try:
        event = json.loads(request.body)
        kind, order = event["type"], event["data"]
        order_id = str(order["id"])
    except (ValueError, KeyError, TypeError):
        return HttpResponse("unreadable", status=400)
    if kind == "order.paid":
        _paid(order, order_id)
    elif kind == "order.refunded" and order.get("status") == "refunded":  # a full refund, not a partial one
        for purchase in Purchase.objects.filter(method=Purchase.POLAR, reference=order_id):
            purchase.refund()
    return HttpResponse(status=204)


def _paid(order: dict, order_id: str) -> None:
    """Switch Premium on. Polar can send the same event again; the order id makes that harmless."""
    done = Purchase.objects.filter(method=Purchase.POLAR, reference=order_id).first()
    if done:
        done.approve()
        return
    # What was paid for comes from the product Polar sold, never from what the browser asked for.
    bought = polar_product(product_id=str(order.get("product_id") or ""))
    if not bought:
        log.error("Polar order %s is for a product we don't know", order_id)
        notify_owner("A card payment needs you", f"Polar order {order_id} is for a product that isn't in your settings.")
        return
    fields = {"plan": bought["plan"], "region": bought["region"], "days": PLANS[bought["plan"]]["days"],
              "amount": PRICES[bought["region"]].amount(bought["plan"])}
    purchase = _started((order.get("metadata") or {}).get("reference_id"))
    if purchase is None:
        email = ((order.get("customer") or {}).get("email") or "").strip()
        user = get_user_model().objects.filter(email__iexact=email).first() if email else None
        purchase = Purchase(user=user, method=Purchase.POLAR)
    for k, v in fields.items():
        setattr(purchase, k, v)
    purchase.reference, purchase.status = order_id, Purchase.WAITING
    try:
        with transaction.atomic():
            purchase.save()
    except IntegrityError:  # the same event arrived twice at once
        return
    if purchase.approve():
        notify_owner(f"{settings.SITE_NAME}: you made a sale", f"{purchase.amount}, {PLANS[purchase.plan]['name']}, by card.")
    else:
        notify_owner("A card payment needs you", f"Polar order {order_id} doesn't match an account. Open it in the "
                                                 "admin, choose the buyer's account, save, then approve it.")


def _started(reference) -> Purchase | None:
    from django.core.exceptions import ValidationError

    try:
        return Purchase.objects.filter(pk=reference, method=Purchase.POLAR, status=Purchase.STARTED).first() if reference else None
    except (ValidationError, ValueError):
        return None
