import base64
import hmac
import json

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit import audit
from core.exceptions import error_response
from core.schema import errors

from . import google_play
from .entitlements import entitlements
from .models import PaymentEvent, Plan, Subscription

DISABLED_BN = "সাবস্ক্রিপশন এখনো চালু হয়নি — সব পাঠ এখন বিনামূল্যে।"


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["code", "name_bn", "name_en", "description_bn", "price_minor", "currency", "interval", "entitlements",
                  "google_play_product_id"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    is_entitled = serializers.BooleanField(read_only=True)

    class Meta:
        model = Subscription
        fields = ["plan", "provider", "status", "current_period_end", "auto_renew", "is_entitled", "is_test"]


@extend_schema(tags=["subscriptions"], responses={200: inline_serializer("Plans", {
    "enabled": serializers.BooleanField(), "plans": PlanSerializer(many=True)})})
class PlansView(APIView):
    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"enabled": settings.SUBSCRIPTIONS_ENABLED,
                         "plans": PlanSerializer(Plan.objects.filter(active=True), many=True).data})


@extend_schema(tags=["subscriptions"], responses={200: inline_serializer("MySubscription", {
    "enabled": serializers.BooleanField(), "entitlements": serializers.ListField(child=serializers.CharField()),
    "subscriptions": SubscriptionSerializer(many=True), "obfuscated_account_id": serializers.CharField()})})
class MySubscriptionView(APIView):
    def get(self, request):
        subs = request.user.subscriptions.select_related("plan")
        return Response({
            "enabled": settings.SUBSCRIPTIONS_ENABLED,
            "entitlements": sorted(entitlements(request.user)),
            "subscriptions": SubscriptionSerializer(subs, many=True).data,
            # The app passes this to Play Billing (setObfuscatedAccountId) so notifications can be matched.
            "obfuscated_account_id": str(request.user.pk),
        })


class VerifySerializer(serializers.Serializer):
    purchase_token = serializers.CharField(max_length=512)


@extend_schema(tags=["subscriptions"], request=VerifySerializer, responses={200: SubscriptionSerializer, **errors(400, 403, 502, 503)})
class GooglePlayVerifyView(APIView):
    """The app calls this right after a Play purchase. The server checks the token with Google."""

    def post(self, request):
        if not settings.SUBSCRIPTIONS_ENABLED:
            return error_response("subscriptions_disabled", 503, message_bn=DISABLED_BN)
        ser = VerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            sub = google_play.sync_purchase(ser.validated_data["purchase_token"], user=request.user)
        except google_play.PlayError as exc:
            return error_response(exc.code, exc.status, message_bn="কেনাকাটা যাচাই করা যায়নি। একটু পরে আবার চেষ্টা করুন।")
        audit(request, "subscription.verified", target=sub, status=sub.status, plan=sub.plan.code)
        return Response(SubscriptionSerializer(sub).data)


@extend_schema(tags=["subscriptions"], request=None, responses={204: None, **errors(403)})
class GooglePlayRTDNView(APIView):
    """Pub/Sub push endpoint for Real-time Developer Notifications. The push subscription URL carries a secret:
    https://<domain>/api/v1/subscriptions/google-play/rtdn/?token=<GOOGLE_PLAY_RTDN_TOKEN>"""

    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        expected = settings.GOOGLE_PLAY_RTDN_TOKEN
        if not expected or not hmac.compare_digest(request.query_params.get("token", ""), expected):
            return error_response("permission_denied", 403, message_bn="অনুমতি নেই।")
        message = (request.data or {}).get("message") or {}
        message_id = str(message.get("messageId") or message.get("message_id") or "")
        try:
            note = json.loads(base64.b64decode(message.get("data", "")).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return Response(status=204)  # malformed: acknowledge so Pub/Sub does not retry forever
        if note.get("packageName") and note["packageName"] != settings.GOOGLE_PLAY_PACKAGE:
            return Response(status=204)
        sub_note = note.get("subscriptionNotification")
        kind = f"subscription:{sub_note.get('notificationType')}" if sub_note else next(
            (k for k in ("testNotification", "voidedPurchaseNotification", "oneTimeProductNotification") if k in note), "unknown")
        try:
            with transaction.atomic():  # savepoint: a duplicate must not break the surrounding transaction
                event = PaymentEvent.objects.create(provider="google_play", event_id=message_id or note.get("eventTimeMillis", ""),
                                                    event_type=kind, payload=note)
        except IntegrityError:
            return Response(status=204)  # duplicate delivery
        if sub_note and sub_note.get("purchaseToken"):
            try:
                google_play.sync_purchase(sub_note["purchaseToken"],
                                          revoked=sub_note.get("notificationType") == google_play.REVOKED_NOTIFICATION)
            except google_play.PlayError as exc:
                event.error = str(exc)[:300]
                event.save(update_fields=["error"])
                if exc.status >= 500:
                    event.delete()  # let Pub/Sub retry later (non-2xx)
                    return error_response(exc.code, 503, message_bn="")
        event.processed_at = timezone.now()
        event.save(update_fields=["processed_at"])
        return Response(status=204)
