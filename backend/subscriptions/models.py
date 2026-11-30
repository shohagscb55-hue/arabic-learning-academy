"""Plans, subscriptions and payment events. Everything is switched off by SUBSCRIPTIONS_ENABLED (default off):
while it is off, every learner has every entitlement, exactly as before this app existed."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Plan(models.Model):
    code = models.SlugField(max_length=40, unique=True)
    name_bn = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120, blank=True)
    description_bn = models.TextField(blank=True)
    price_minor = models.PositiveIntegerField(help_text="Price in the smallest unit (halalas, poisha); shown for information")
    currency = models.CharField(max_length=3, default="SAR")
    interval = models.CharField(max_length=8, choices=[("month", "Monthly"), ("year", "Yearly")], default="month")
    entitlements = models.JSONField(default=list, help_text='e.g. ["premium_content", "ai_plus"]')
    google_play_product_id = models.CharField(max_length=100, blank=True, unique=True, null=True)
    active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "price_minor"]

    def __str__(self):
        return self.code


class Subscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        GRACE = "grace", "Payment problem, still active (grace period)"
        ON_HOLD = "on_hold", "On hold (payment failed)"
        PAUSED = "paused", "Paused"
        CANCELED = "canceled", "Canceled (active until the period ends)"
        EXPIRED = "expired", "Expired"
        PENDING = "pending", "Pending payment"
        REVOKED = "revoked", "Revoked / refunded"

    ENTITLED = {Status.ACTIVE, Status.GRACE, Status.CANCELED}

    class Provider(models.TextChoices):
        GOOGLE_PLAY = "google_play", "Google Play"
        MANUAL = "manual", "Granted by an admin"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    provider = models.CharField(max_length=12, choices=Provider.choices)
    external_id = models.CharField(max_length=512, blank=True, help_text="Google Play purchase token")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=False)
    is_test = models.BooleanField(default=False, help_text="Google Play license-tester purchase")
    order_id = models.CharField(max_length=100, blank=True)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [models.UniqueConstraint(fields=["provider", "external_id"], condition=~models.Q(external_id=""),
                                               name="uniq_subscription_external_id")]

    @property
    def is_entitled(self) -> bool:
        if self.status not in self.ENTITLED:
            return False
        return self.current_period_end is None or self.current_period_end > timezone.now()

    def __str__(self):
        return f"{self.user_id} {self.plan_id} {self.status}"


class PaymentEvent(models.Model):
    """Incoming provider notifications, kept for idempotency (message id) and debugging."""

    provider = models.CharField(max_length=12)
    event_id = models.CharField(max_length=200)
    event_type = models.CharField(max_length=60)
    payload = models.JSONField(default=dict)
    processed_at = models.DateTimeField(null=True, blank=True)
    error = models.CharField(max_length=300, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
        constraints = [models.UniqueConstraint(fields=["provider", "event_id"], name="uniq_payment_event")]
