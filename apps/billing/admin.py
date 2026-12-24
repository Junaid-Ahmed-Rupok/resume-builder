from django.contrib import admin

from .models import Purchase, Subscription


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ["created", "status", "method", "amount", "reference", "payer", "user", "days"]
    list_filter = ["status", "method", "plan", "region"]
    search_fields = ["reference", "payer", "user__email"]
    autocomplete_fields = ["user"]
    readonly_fields = ["status", "created", "decided"]  # change status with the actions, so days are always counted
    actions = ["approve", "reject", "refund"]

    def _run(self, request, queryset, method, word):
        n = sum(bool(getattr(p, method)()) for p in queryset)
        self.message_user(request, f"{n} {word}. {queryset.count() - n} left as they were.")

    @admin.action(description="Approve: I can see this payment (switches Premium on)")
    def approve(self, request, queryset):
        self._run(request, queryset, "approve", "approved")

    @admin.action(description="Reject: no such payment")
    def reject(self, request, queryset):
        self._run(request, queryset, "reject", "rejected")

    @admin.action(description="Mark as refunded (takes the days back)")
    def refund(self, request, queryset):
        self._run(request, queryset, "refund", "refunded")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ["user", "premium_until", "provisional_until"]
    search_fields = ["user__email"]
    autocomplete_fields = ["user"]
