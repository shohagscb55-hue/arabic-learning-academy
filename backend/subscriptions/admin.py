from django.contrib import admin

from core.audit import audit

from .models import PaymentEvent, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["code", "name_bn", "price_minor", "currency", "interval", "google_play_product_id", "active"]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ["user", "plan", "provider", "status", "current_period_end", "auto_renew", "is_test", "updated_at"]
    list_filter = ["status", "provider", "plan", "is_test"]
    search_fields = ["user__username", "user__email", "order_id"]
    readonly_fields = ["external_id", "order_id", "created_at", "updated_at"]

    def save_model(self, request, obj, form, change):
        if not change and not obj.provider:
            obj.provider = Subscription.Provider.MANUAL
        super().save_model(request, obj, form, change)
        audit(request, "subscription.admin_saved", target=obj, status=obj.status, plan=obj.plan.code)


@admin.register(PaymentEvent)
class PaymentEventAdmin(admin.ModelAdmin):
    list_display = ["received_at", "provider", "event_type", "event_id", "processed_at", "error"]
    list_filter = ["provider", "event_type"]
    readonly_fields = [f.name for f in PaymentEvent._meta.fields]
