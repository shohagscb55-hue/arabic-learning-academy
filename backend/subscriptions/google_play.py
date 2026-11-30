"""Google Play Billing: server-side verification of subscription purchases and Real-time Developer
Notifications (RTDN, Pub/Sub push).

The app sends the purchase token after a purchase; the server never trusts the device and asks the Google Play
Developer API (purchases.subscriptionsv2.get) for the real state, acknowledges new purchases (otherwise Google
refunds them after 3 days), and stores the result. RTDN only says "something changed": the server re-reads the
purchase the same way.

Configuration: GOOGLE_PLAY_PACKAGE (e.g. com.arabicacademy.app) and GOOGLE_PLAY_SERVICE_ACCOUNT_FILE (JSON key of
a service account invited in the Play Console with "View financial data" and "Manage orders").
"""
import logging
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.utils.dateparse import parse_datetime

from .models import Plan, Subscription

logger = logging.getLogger(__name__)
API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
SCOPE = "https://www.googleapis.com/auth/androidpublisher"

STATE_MAP = {
    "SUBSCRIPTION_STATE_ACTIVE": Subscription.Status.ACTIVE,
    "SUBSCRIPTION_STATE_IN_GRACE_PERIOD": Subscription.Status.GRACE,
    "SUBSCRIPTION_STATE_ON_HOLD": Subscription.Status.ON_HOLD,
    "SUBSCRIPTION_STATE_PAUSED": Subscription.Status.PAUSED,
    "SUBSCRIPTION_STATE_CANCELED": Subscription.Status.CANCELED,
    "SUBSCRIPTION_STATE_EXPIRED": Subscription.Status.EXPIRED,
    "SUBSCRIPTION_STATE_PENDING": Subscription.Status.PENDING,
    "SUBSCRIPTION_STATE_PENDING_PURCHASE_CANCELED": Subscription.Status.EXPIRED,
}
REVOKED_NOTIFICATION = 12  # SUBSCRIPTION_REVOKED: refunded / revoked, no access even before expiry


class PlayError(Exception):
    def __init__(self, message: str, *, status: int = 502, code: str = "play_error"):
        super().__init__(message)
        self.status = status
        self.code = code


def _session():
    """Authorised HTTP session (google-auth). Separate function so tests can replace it."""
    if not (settings.GOOGLE_PLAY_PACKAGE and settings.GOOGLE_PLAY_SERVICE_ACCOUNT_FILE):
        raise PlayError("Google Play verification is not configured", status=503, code="play_not_configured")
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    creds = service_account.Credentials.from_service_account_file(settings.GOOGLE_PLAY_SERVICE_ACCOUNT_FILE, scopes=[SCOPE])
    return AuthorizedSession(creds)


def fetch_purchase(token: str) -> dict:
    url = f"{API}/{settings.GOOGLE_PLAY_PACKAGE}/purchases/subscriptionsv2/tokens/{token}"
    r = _session().get(url, timeout=20)
    if r.status_code in (400, 404, 410):
        raise PlayError("Unknown or invalid purchase token", status=400, code="invalid_purchase")
    if r.status_code != 200:
        logger.warning("Play API %s: %s", r.status_code, r.text[:200])
        raise PlayError(f"Google Play API returned {r.status_code}")
    return r.json()


def acknowledge(product_id: str, token: str) -> None:
    url = f"{API}/{settings.GOOGLE_PLAY_PACKAGE}/purchases/subscriptions/{product_id}/tokens/{token}:acknowledge"
    r = _session().post(url, json={}, timeout=20)
    if r.status_code not in (200, 204):
        logger.warning("Play acknowledge %s: %s", r.status_code, r.text[:200])
        raise PlayError(f"acknowledge failed ({r.status_code})")


def _expiry(items: list[dict]) -> datetime | None:
    times = [parse_datetime(i["expiryTime"]) for i in items if i.get("expiryTime")]
    return max(t for t in times if t) if times else None


@transaction.atomic
def sync_purchase(token: str, *, user=None, revoked: bool = False) -> Subscription:
    """Read the purchase from Google and store it. `user` is required for a first purchase (from the app);
    notifications only update purchases we already know (or that carry the user id we set as obfuscated id)."""
    data = fetch_purchase(token)
    items = data.get("lineItems") or []
    product_id = items[0].get("productId", "") if items else ""
    plan = Plan.objects.filter(google_play_product_id=product_id).first()
    if plan is None:
        raise PlayError(f"No plan for Play product {product_id!r}", status=400, code="unknown_product")

    sub = Subscription.objects.select_for_update().filter(provider=Subscription.Provider.GOOGLE_PLAY, external_id=token).first()
    linked = data.get("linkedPurchaseToken")
    if sub is None and linked:  # upgrade / resubscribe: the old token's subscription continues under the new one
        old = Subscription.objects.filter(provider=Subscription.Provider.GOOGLE_PLAY, external_id=linked).first()
        if old:
            old.status = Subscription.Status.EXPIRED
            old.save(update_fields=["status", "updated_at"])
            user = user or old.user
    if sub is None:
        owner_hint = (data.get("externalAccountIdentifiers") or {}).get("obfuscatedExternalAccountId", "")
        if user is None:
            from django.contrib.auth import get_user_model
            user = get_user_model().objects.filter(pk=owner_hint).first() if owner_hint.isdigit() else None
        if user is None:
            raise PlayError("Purchase not linked to a learner yet", status=404, code="unknown_purchase")
        if owner_hint and owner_hint != str(user.pk):
            raise PlayError("This purchase belongs to another account", status=403, code="purchase_owner_mismatch")
        sub = Subscription(user=user, provider=Subscription.Provider.GOOGLE_PLAY, external_id=token)
    elif user is not None and sub.user_id != user.pk:
        raise PlayError("This purchase belongs to another account", status=403, code="purchase_owner_mismatch")

    sub.plan = plan
    sub.status = Subscription.Status.REVOKED if revoked else STATE_MAP.get(data.get("subscriptionState", ""),
                                                                          Subscription.Status.PENDING)
    sub.current_period_end = _expiry(items)
    sub.auto_renew = bool((items[0].get("autoRenewingPlan") or {}).get("autoRenewEnabled")) if items else False
    sub.is_test = "testPurchase" in data
    sub.order_id = (items[0].get("latestSuccessfulOrderId") or "") if items else ""
    sub.save()

    if data.get("acknowledgementState") == "ACKNOWLEDGEMENT_STATE_PENDING" and sub.status in Subscription.ENTITLED:
        acknowledge(product_id, token)
    return sub
