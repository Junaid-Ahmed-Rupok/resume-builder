"""Premium passes. A pass is paid for once and never renews by itself.

`Purchase` is one payment (bKash, or a card through Polar). Approving it adds its days
to the buyer's `Subscription`, which is all `apps.documents.plans.is_premium` looks at.
"""
from __future__ import annotations

import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class Subscription(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscription")
    premium_until = models.DateTimeField(null=True, blank=True)
    # Premium while a bKash payment waits to be checked (BKASH_PROVISIONAL_HOURS), once per account.
    provisional_until = models.DateTimeField(null=True, blank=True)
    provisional_used = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Premium access"
        verbose_name_plural = "Premium access"

    def __str__(self):
        return f"{self.user} until {self.premium_until:%d %b %Y}" if self.premium_until else str(self.user)

    def is_active(self) -> bool:
        now = timezone.now()
        return any(t and t > now for t in (self.premium_until, self.provisional_until))

    @property
    def confirmed(self) -> bool:
        return bool(self.premium_until and self.premium_until > timezone.now())

    @property
    def days_left(self) -> int:
        if not self.confirmed:
            return 0
        return max(1, (self.premium_until - timezone.now()).days)


class Purchase(models.Model):
    BKASH, POLAR = "bkash", "polar"
    METHODS = [(BKASH, "bKash"), (POLAR, "Card (Polar)")]
    STARTED, WAITING, PAID, REJECTED, REFUNDED = "started", "waiting", "paid", "rejected", "refunded"
    STATUSES = [(STARTED, "Sent to checkout"), (WAITING, "Waiting for you to check"), (PAID, "Paid"),
                (REJECTED, "Payment not found"), (REFUNDED, "Refunded")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Empty only when a card payment arrives that we can't match to an account.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="purchases")
    plan = models.CharField(max_length=10)
    region = models.CharField(max_length=10)
    days = models.PositiveIntegerField()
    amount = models.CharField(max_length=40, help_text="The price shown to the buyer.")
    method = models.CharField(max_length=10, choices=METHODS)
    status = models.CharField(max_length=10, choices=STATUSES, default=STARTED, db_index=True)
    # bKash TrxID or Polar order id. Unique per method, so one payment can't be used twice.
    reference = models.CharField(max_length=80, blank=True)
    payer = models.CharField(max_length=20, blank=True, help_text="Last digits of the bKash number that paid.")
    note = models.CharField(max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    decided = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created"]
        constraints = [models.UniqueConstraint(fields=["method", "reference"], condition=~models.Q(reference=""),
                                               name="one_purchase_per_payment")]

    def __str__(self):
        return f"{self.get_method_display()} {self.reference or self.pk} ({self.amount})"

    def start_provisional(self) -> bool:
        """Let the buyer in while we check a bKash payment by hand. Once per account."""
        hours = settings.BKASH_PROVISIONAL_HOURS
        if hours <= 0 or not self.user_id:
            return False
        with transaction.atomic():
            sub, _ = Subscription.objects.select_for_update().get_or_create(user=self.user)
            if sub.provisional_used:
                return False
            sub.provisional_used = True
            sub.provisional_until = timezone.now() + timedelta(hours=hours)
            sub.save()
        return True

    def approve(self) -> bool:
        """Count this payment, once. Returns False if it was already counted (or has no account)."""
        with transaction.atomic():
            me = Purchase.objects.select_for_update().get(pk=self.pk)
            if me.status in (self.PAID, self.REFUNDED) or not me.user_id:
                return False
            sub, _ = Subscription.objects.select_for_update().get_or_create(user=me.user)
            now = timezone.now()
            start = sub.premium_until if sub.premium_until and sub.premium_until > now else now
            sub.premium_until = start + timedelta(days=me.days)
            sub.provisional_until = None
            sub.provisional_used = False  # they paid for real, so trust them the next time too
            sub.save()
            me.status, me.decided = self.PAID, now
            me.save()
        self.refresh_from_db()
        return True

    def reject(self) -> bool:
        with transaction.atomic():
            me = Purchase.objects.select_for_update().get(pk=self.pk)
            if me.status not in (self.STARTED, self.WAITING):
                return False
            me.status, me.decided = self.REJECTED, timezone.now()
            me.save()
            Subscription.objects.filter(user=me.user).update(provisional_until=None)
        self.refresh_from_db()
        return True

    def refund(self) -> bool:
        """Take back the days this payment added."""
        with transaction.atomic():
            me = Purchase.objects.select_for_update().get(pk=self.pk)
            if me.status != self.PAID:
                return False
            sub = Subscription.objects.select_for_update().filter(user=me.user).first()
            if sub and sub.premium_until:
                sub.premium_until -= timedelta(days=me.days)
                sub.save()
            me.status, me.decided = self.REFUNDED, timezone.now()
            me.save()
        self.refresh_from_db()
        return True
