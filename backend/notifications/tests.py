"""Milestone 9 backend: push devices, reminders through the Expo push service, app version check."""
import io
import json
from unittest import mock

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from core.tests.base import ApiTestCase
from notifications.models import PushDevice, PushMessage
from notifications.push import reminder_devices, send
from progress.models import LearningStreak

TOKEN = "ExponentPushToken[abc123]"


def expo_response(tickets):
    resp = mock.MagicMock()
    resp.read.return_value = json.dumps({"data": tickets}).encode()
    cm = mock.MagicMock()
    cm.__enter__.return_value = resp
    return cm


class DeviceApiTests(ApiTestCase):
    def test_register_validate_move_and_delete(self):
        url = "/api/v1/notifications/devices/"
        self.assertEqual(self.client.post(url, {"token": TOKEN}, format="json").status_code, 401)
        self.login()
        self.assertEqual(self.client.post(url, {"token": "not-a-token"}, format="json").status_code, 400)
        r = self.client.post(url, {"token": TOKEN, "platform": "android", "app_version": "1.0.0"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.login(self.other)  # same phone, other account: the token moves
        self.client.post(url, {"token": TOKEN}, format="json")
        self.assertEqual(PushDevice.objects.get(token=TOKEN).user, self.other)
        self.assertEqual(self.client.delete(url, {"token": TOKEN}, format="json").status_code, 204)
        self.assertFalse(PushDevice.objects.exists())

    @override_settings(APP_MIN_VERSION="1.2.0", APP_LATEST_VERSION="1.3.0", APP_STORE_URL="https://play.example/app")
    def test_app_version_is_public(self):
        r = self.client.get("/api/v1/app/version/", HTTP_AUTHORIZATION="Bearer stale")
        self.assertEqual((r.status_code, r.data["min_version"], r.data["latest_version"]), (200, "1.2.0", "1.3.0"))


class PushTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.d1 = PushDevice.objects.create(user=self.user, token=TOKEN)
        self.d2 = PushDevice.objects.create(user=self.other, token="ExponentPushToken[gone]")

    def test_send_records_tickets_and_deactivates_unregistered(self):
        tickets = [{"status": "ok", "id": "t1"},
                   {"status": "error", "message": "gone", "details": {"error": "DeviceNotRegistered"}}]
        with mock.patch("notifications.push.urllib.request.urlopen", return_value=expo_response(tickets)) as op:
            counts = send([self.d1, self.d2], kind="test", title="t", body="b")
        body = json.loads(op.call_args.args[0].data)
        self.assertEqual([m["to"] for m in body], [TOKEN, "ExponentPushToken[gone]"])
        self.assertEqual(body[0]["channelId"], "reminders")
        self.assertEqual(counts, {"sent": 1, "errors": 1, "deactivated": 1})
        self.d2.refresh_from_db()
        self.assertFalse(self.d2.active)
        self.assertEqual(PushMessage.objects.count(), 2)

    def test_network_failure_is_recorded_not_raised(self):
        import urllib.error
        with mock.patch("notifications.push.urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            counts = send([self.d1], kind="test", title="t", body="b")
        self.assertEqual(counts["errors"], 1)
        self.assertEqual(PushMessage.objects.get().ticket_status, "failed")

    def test_reminders_skip_learners_who_studied_today(self):
        LearningStreak.objects.create(user=self.user, current=3, last_active_date=timezone.localdate())
        self.assertEqual([d.user for d in reminder_devices()], [self.other])
        out = io.StringIO()
        call_command("send_study_reminders", "--dry-run", stdout=out)
        self.assertIn("1 device", out.getvalue())
