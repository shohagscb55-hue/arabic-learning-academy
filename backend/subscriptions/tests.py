"""Milestone 11: plans, entitlements (feature flag), Google Play verification and RTDN, premium gating."""
import base64
import json
from datetime import timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone

from accounts.roles import grant
from core.tests.base import ApiTestCase
from courses.models import Course
from subscriptions import google_play
from subscriptions.entitlements import entitlements
from subscriptions.models import PaymentEvent, Plan, Subscription

TOKEN = "purchase-token-1"


def play_purchase(state="SUBSCRIPTION_STATE_ACTIVE", ack="ACKNOWLEDGEMENT_STATE_PENDING", days=30, owner=None, **extra):
    data = {
        "subscriptionState": state, "acknowledgementState": ack,
        "lineItems": [{"productId": "premium_monthly", "expiryTime": (timezone.now() + timedelta(days=days)).isoformat(),
                       "autoRenewingPlan": {"autoRenewEnabled": True}, "latestSuccessfulOrderId": "GPA.1234"}],
    }
    if owner is not None:
        data["externalAccountIdentifiers"] = {"obfuscatedExternalAccountId": str(owner)}
    data.update(extra)
    return data


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body or {}, json.dumps(body or {})

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, purchase, status=200):
        self.purchase, self.status, self.acknowledged = purchase, status, []

    def get(self, url, timeout):
        self.last_get = url
        return FakeResponse(self.status, self.purchase)

    def post(self, url, json, timeout):
        self.acknowledged.append(url)
        return FakeResponse(204)


class SubscriptionBase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.plan = Plan.objects.create(code="premium-monthly", name_bn="প্রিমিয়াম", price_minor=1900, currency="SAR",
                                        entitlements=["premium_content", "ai_plus"], google_play_product_id="premium_monthly")
        self.premium = Course.objects.create(track="saudi", slug="premium-course", title_bn="প্রিমিয়াম কোর্স",
                                             status="published", is_free=False)
        from courses.models import Chapter, Lesson, Unit
        unit = Unit.objects.create(course=self.premium, slug="u", title_bn="ইউনিট")
        chapter = Chapter.objects.create(unit=unit, slug="c", title_bn="অধ্যায়")
        self.premium_lesson = Lesson.objects.create(chapter=chapter, slug="p", title_bn="প্রিমিয়াম পাঠ",
                                                    explanation_bn="গোপন ব্যাখ্যা", status="published")

    def play(self, purchase, status=200):
        session = FakeSession(purchase, status)
        return session, mock.patch.object(google_play, "_session", return_value=session)


class FlagOffTests(SubscriptionBase):
    def test_everything_is_open_while_disabled(self):
        self.assertEqual(entitlements(self.user), {"premium_content", "ai_plus"})
        self.login()
        self.assertEqual(self.client.get(f"/api/v1/lessons/{self.premium_lesson.id}/").status_code, 200)
        r = self.client.post("/api/v1/subscriptions/google-play/verify/", {"purchase_token": TOKEN}, format="json")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (503, "subscriptions_disabled"))
        plans = self.client.get("/api/v1/subscriptions/plans/").data
        self.assertEqual((plans["enabled"], plans["plans"][0]["code"]), (False, "premium-monthly"))
        # AI allowance unchanged while subscriptions are off: free learners stay on the free tier.
        self.assertEqual(self.client.get("/api/v1/ai/usage/").data["tier"], "free")


@override_settings(SUBSCRIPTIONS_ENABLED=True, GOOGLE_PLAY_PACKAGE="com.arabicacademy.app", GOOGLE_PLAY_RTDN_TOKEN="rtdn-secret")
class FlagOnTests(SubscriptionBase):
    def test_premium_lesson_is_locked_without_entitlement(self):
        self.login()
        r = self.client.get(f"/api/v1/lessons/{self.premium_lesson.id}/")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (403, "premium_required"))
        self.assertEqual(self.client.get(f"/api/v1/lessons/{self.lesson.id}/").status_code, 200)  # free course
        public = self.client.get(f"/api/v1/public/lessons/{self.premium_lesson.id}/").data
        self.assertTrue(public["premium_locked"])
        self.assertEqual(public["blocks"], [])
        self.assertNotIn("গোপন", json.dumps(public, ensure_ascii=False))
        # Content roles and admin-granted premium (scholarship) always have access.
        grant(self.user, "premium_student")
        self.assertEqual(self.client.get(f"/api/v1/lessons/{self.premium_lesson.id}/").status_code, 200)

    def test_verify_purchase_grants_and_acknowledges(self):
        self.login()
        session, patch = self.play(play_purchase(owner=self.user.pk))
        with patch:
            r = self.client.post("/api/v1/subscriptions/google-play/verify/", {"purchase_token": TOKEN}, format="json")
        self.assertEqual((r.status_code, r.data["status"], r.data["is_entitled"]), (200, "active", True))
        self.assertTrue(session.last_get.endswith(f"/applications/com.arabicacademy.app/purchases/subscriptionsv2/tokens/{TOKEN}"))
        self.assertEqual(len(session.acknowledged), 1)
        self.assertTrue(session.acknowledged[0].endswith(f"/purchases/subscriptions/premium_monthly/tokens/{TOKEN}:acknowledge"))
        self.assertEqual(self.client.get(f"/api/v1/lessons/{self.premium_lesson.id}/").status_code, 200)
        me = self.client.get("/api/v1/subscriptions/me/").data
        self.assertEqual((me["entitlements"], me["obfuscated_account_id"]), (["ai_plus", "premium_content"], str(self.user.pk)))
        self.assertEqual(self.client.get("/api/v1/ai/usage/").data["tier"], "premium")

    def test_token_of_another_account_is_rejected(self):
        self.login()
        session, patch = self.play(play_purchase(owner=self.other.pk))
        with patch:
            r = self.client.post("/api/v1/subscriptions/google-play/verify/", {"purchase_token": TOKEN}, format="json")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (403, "purchase_owner_mismatch"))
        self.assertFalse(Subscription.objects.exists())

    def test_invalid_token_and_unknown_product(self):
        self.login()
        _, patch = self.play({}, status=410)
        with patch:
            r = self.client.post("/api/v1/subscriptions/google-play/verify/", {"purchase_token": "bad"}, format="json")
        self.assertEqual(r.data["error"]["code"], "invalid_purchase")
        purchase = play_purchase(owner=self.user.pk)
        purchase["lineItems"][0]["productId"] = "nope"
        _, patch = self.play(purchase)
        with patch:
            r = self.client.post("/api/v1/subscriptions/google-play/verify/", {"purchase_token": TOKEN}, format="json")
        self.assertEqual(r.data["error"]["code"], "unknown_product")

    def rtdn(self, notification_type, message_id="m1", token="rtdn-secret"):
        note = {"version": "1.0", "packageName": "com.arabicacademy.app", "eventTimeMillis": "1",
                "subscriptionNotification": {"version": "1.0", "notificationType": notification_type, "purchaseToken": TOKEN}}
        body = {"message": {"data": base64.b64encode(json.dumps(note).encode()).decode(), "messageId": message_id},
                "subscription": "projects/p/subscriptions/s"}
        return self.client.post(f"/api/v1/subscriptions/google-play/rtdn/?token={token}", body, format="json")

    def test_rtdn_updates_state_is_idempotent_and_needs_the_secret(self):
        sub = Subscription.objects.create(user=self.user, plan=self.plan, provider="google_play", external_id=TOKEN,
                                          status="active", current_period_end=timezone.now() + timedelta(days=3))
        self.assertEqual(self.rtdn(13, token="wrong").status_code, 403)
        _, patch = self.play(play_purchase(state="SUBSCRIPTION_STATE_EXPIRED", ack="ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED", days=-1))
        with patch:
            self.assertEqual(self.rtdn(13).status_code, 204)
            self.assertEqual(self.rtdn(13).status_code, 204)  # Pub/Sub redelivery: ignored
        sub.refresh_from_db()
        self.assertEqual(sub.status, "expired")
        self.assertEqual(PaymentEvent.objects.count(), 1)
        self.login()
        self.assertEqual(self.client.get(f"/api/v1/lessons/{self.premium_lesson.id}/").status_code, 403)

    def test_revoked_purchase_loses_access_immediately(self):
        Subscription.objects.create(user=self.user, plan=self.plan, provider="google_play", external_id=TOKEN,
                                    status="active", current_period_end=timezone.now() + timedelta(days=20))
        _, patch = self.play(play_purchase(state="SUBSCRIPTION_STATE_ACTIVE", ack="ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED"))
        with patch:
            self.rtdn(12, message_id="m-revoke")
        self.assertEqual(Subscription.objects.get().status, "revoked")
        self.assertNotIn("premium_content", entitlements(self.user))

    def test_grace_and_canceled_keep_access_until_expiry(self):
        sub = Subscription.objects.create(user=self.user, plan=self.plan, provider="google_play", external_id=TOKEN,
                                          status="canceled", current_period_end=timezone.now() + timedelta(days=2))
        self.assertTrue(sub.is_entitled)
        sub.current_period_end = timezone.now() - timedelta(minutes=1)
        self.assertFalse(sub.is_entitled)
        sub.status, sub.current_period_end = "on_hold", timezone.now() + timedelta(days=5)
        self.assertFalse(sub.is_entitled)

    def test_premium_exercises_are_gated(self):
        from examinations.models import Answer, Exercise, Question
        ex = Exercise.objects.create(lesson=self.premium_lesson, title_bn="অনুশীলন")
        q = Question.objects.create(exercise=ex, kind="bn_to_ar", prompt_bn="বই", explanation_bn="-")
        Answer.objects.create(question=q, text="كتاب", is_correct=True)
        self.login()
        r = self.client.post(f"/api/v1/exercises/questions/{q.id}/check/", {"response_text": "كتاب"}, format="json")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (403, "premium_required"))
        self.assertEqual(self.client.get(f"/api/v1/exercises/{ex.id}/").status_code, 404)
