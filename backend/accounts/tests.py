import io
import json
import re
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from accounts import roles
from accounts.identity import normalize_phone
from accounts.models import Role, User, VerificationCode
from core.models import AuditLog
from core.tests.base import ApiTestCase

CODE = re.compile(r"\b(\d{6})\b")


def last_email_code():
    return CODE.search(mail.outbox[-1].body).group(1)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", SMS_PROVIDER="console", DEBUG=True)
class RegistrationAndLoginTests(ApiTestCase):
    def test_phone_normalisation(self):
        self.assertEqual(normalize_phone("+966 55 123 4567"), "+966551234567")
        self.assertEqual(normalize_phone("00880 1712-345678"), "+8801712345678")
        self.assertIsNone(normalize_phone("0551234567"))          # local number without country code
        self.assertIsNone(normalize_phone("+12"))
        self.assertIsNone(normalize_phone("abc"))

    def test_register_with_email_sends_code_and_gets_student_role(self):
        r = self.client.post("/api/v1/auth/register/", {"email": "New@Example.com", "password": "Learn-Arabic-2026",
                                                     "display_name": "নতুন"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["user"]["email"], "new@example.com")
        self.assertEqual(r.data["user"]["roles"], ["student"])
        self.assertFalse(r.data["user"]["email_verified"])
        self.assertTrue(r.data["user"]["username"].startswith("new"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn(last_email_code(), str(VerificationCode.objects.values_list("code_hash", flat=True)))

    def test_register_with_phone_only(self):
        r = self.client.post("/api/v1/auth/register/", {"phone": "+966 55 000 1111", "password": "Learn-Arabic-2026"},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["user"]["phone"], "+966550001111")
        self.assertIsNone(r.data["user"]["email"])
        self.assertTrue(VerificationCode.objects.filter(purpose="verify_phone").exists())

    def test_register_requires_email_or_phone_and_valid_phone(self):
        self.assertEqual(self.client.post("/api/v1/auth/register/", {"password": "Learn-Arabic-2026"},
                                          format="json").status_code, 400)
        r = self.client.post("/api/v1/auth/register/", {"phone": "0551234567", "password": "Learn-Arabic-2026"},
                             format="json")
        self.assertIn("+9665", str(r.data["error"]["fields"]["phone"]))

    def test_login_with_email_phone_or_username(self):
        self.user.phone = "+8801712345678"
        self.user.save()
        for ident in ["karim", "KARIM@example.com", "+880 1712 345678"]:
            r = self.client.post("/api/v1/auth/login/", {"login": ident, "password": "Str0ng-pass-123"}, format="json")
            self.assertEqual(r.status_code, 200, (ident, r.data))
            self.assertIn("access", r.data)
        self.assertEqual(AuditLog.objects.filter(action="auth.login", actor=self.user).count(), 3)

    def test_login_failure_is_generic(self):
        a = self.client.post("/api/v1/auth/login/", {"login": "karim", "password": "wrong"}, format="json")
        b = self.client.post("/api/v1/auth/login/", {"login": "nobody", "password": "wrong"}, format="json")
        self.assertEqual((a.status_code, b.status_code), (401, 401))
        self.assertEqual(a.data["error"]["message_bn"], b.data["error"]["message_bn"])
        self.assertEqual(a.data["error"]["code"], "invalid_credentials")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", SMS_PROVIDER="console", DEBUG=True)
class VerificationTests(ApiTestCase):
    def test_email_verification_flow_and_attempt_limit(self):
        self.login()
        r = self.client.post("/api/v1/auth/verify/request/", {"channel": "email"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        code = last_email_code()
        wrong = "000000" if code != "000000" else "111111"
        self.assertEqual(self.client.post("/api/v1/auth/verify/confirm/", {"channel": "email", "code": wrong},
                                          format="json").status_code, 400)
        r = self.client.post("/api/v1/auth/verify/confirm/", {"channel": "email", "code": code}, format="json")
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)
        # code cannot be reused
        self.assertEqual(self.client.post("/api/v1/auth/verify/confirm/", {"channel": "email", "code": code},
                                          format="json").status_code, 400)

    def test_code_locks_after_five_wrong_attempts(self):
        obj, code = VerificationCode.issue(self.user, channel="email", purpose="verify_email", target=self.user.email)
        for _ in range(5):
            self.assertFalse(obj.check_code("999999" if code != "999999" else "888888"))
        self.assertFalse(obj.check_code(code))  # locked even with the right code

    def test_expired_code_rejected(self):
        obj, code = VerificationCode.issue(self.user, channel="email", purpose="verify_email", target=self.user.email)
        obj.expires_at = timezone.now() - timedelta(seconds=1)
        obj.save()
        self.assertFalse(obj.check_code(code))

    def test_resend_cooldown(self):
        self.login()
        self.client.post("/api/v1/auth/verify/request/", {"channel": "email"}, format="json")
        r = self.client.post("/api/v1/auth/verify/request/", {"channel": "email"}, format="json")
        self.assertEqual(r.status_code, 429)

    def test_changing_email_resets_verification(self):
        self.user.email_verified_at = timezone.now()
        self.user.save()
        self.login()
        r = self.client.patch("/api/v1/users/me/", {"email": "karim2@example.com"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data["email_verified"])

    @override_settings(SMS_PROVIDER="disabled")
    def test_sms_unavailable_without_provider(self):
        self.user.phone = "+966550002222"
        self.user.save()
        self.login()
        r = self.client.post("/api/v1/auth/verify/request/", {"channel": "sms"}, format="json")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(self.client.post("/api/v1/auth/otp/request/", {"phone": "+966550002222"},
                                          format="json").status_code, 503)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", SMS_PROVIDER="console", DEBUG=True)
class PasswordResetAndOTPTests(ApiTestCase):
    def test_forgot_password_does_not_reveal_accounts(self):
        a = self.client.post("/api/v1/auth/password/forgot/", {"login": "karim@example.com"}, format="json")
        b = self.client.post("/api/v1/auth/password/forgot/", {"login": "ghost@example.com"}, format="json")
        self.assertEqual((a.status_code, b.status_code), (200, 200))
        self.assertEqual(a.data, b.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_password_logs_out_everywhere(self):
        old = self.client.post("/api/v1/auth/login/", {"login": "karim", "password": "Str0ng-pass-123"}, format="json")
        self.client.post("/api/v1/auth/password/forgot/", {"login": "karim"}, format="json")
        r = self.client.post("/api/v1/auth/password/reset/", {"login": "karim", "code": last_email_code(),
                                                           "new_password": "Brand-New-Pass-77"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": old.data["refresh"]},
                                          format="json").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/login/", {"login": "karim", "password": "Brand-New-Pass-77"},
                                          format="json").status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)

    def test_reset_rejects_weak_password_and_wrong_code(self):
        self.client.post("/api/v1/auth/password/forgot/", {"login": "karim"}, format="json")
        code = last_email_code()
        r = self.client.post("/api/v1/auth/password/reset/", {"login": "karim", "code": code, "new_password": "123"},
                             format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/v1/auth/password/reset/", {"login": "karim", "code": "000000" if code != "000000"
                                                           else "111111", "new_password": "Brand-New-Pass-77"},
                             format="json")
        self.assertEqual(r.status_code, 400)

    def test_otp_login_with_phone(self):
        self.user.phone = "+966550003333"
        self.user.save()
        with self.assertLogs("accounts.messaging", level="WARNING") as logs:
            self.client.post("/api/v1/auth/otp/request/", {"phone": "+966 55 000 3333"}, format="json")
        code = CODE.search(logs.output[0]).group(1)
        r = self.client.post("/api/v1/auth/otp/login/", {"phone": "+966550003333", "code": code}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["user"]["phone_verified"])


class GoogleLoginTests(ApiTestCase):
    @override_settings(GOOGLE_CLIENT_IDS=[])
    def test_disabled_without_client_ids(self):
        r = self.client.post("/api/v1/auth/google/", {"id_token": "x"}, format="json")
        self.assertEqual(r.status_code, 503)

    @override_settings(GOOGLE_CLIENT_IDS=["web-client"])
    def test_creates_account_with_verified_email(self):
        claims = {"aud": "web-client", "iss": "https://accounts.google.com", "email": "Amina@Gmail.com",
                  "email_verified": True, "name": "Amina"}
        with mock.patch("google.oauth2.id_token.verify_oauth2_token", return_value=claims):
            r = self.client.post("/api/v1/auth/google/", {"id_token": "tok"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        user = User.objects.get(email="amina@gmail.com")
        self.assertTrue(user.email_verified)
        self.assertFalse(user.has_usable_password())

    @override_settings(GOOGLE_CLIENT_IDS=["web-client"])
    def test_rejects_wrong_audience_and_unverified_email(self):
        for claims in [{"aud": "other", "iss": "accounts.google.com", "email": "a@b.c", "email_verified": True},
                       {"aud": "web-client", "iss": "accounts.google.com", "email": "a@b.c", "email_verified": False}]:
            with mock.patch("google.oauth2.id_token.verify_oauth2_token", return_value=claims):
                r = self.client.post("/api/v1/auth/google/", {"id_token": "tok"}, format="json")
            self.assertEqual(r.status_code, 401)


class RolesTests(ApiTestCase):
    def test_new_users_are_students_and_flags_follow_roles(self):
        self.assertEqual(self.user.roles, {"student"})
        roles.grant(self.user, Role.CONTENT_MANAGER)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_staff)
        self.assertTrue(self.user.can_manage_content)
        roles.revoke(self.user, Role.CONTENT_MANAGER)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)

    def test_students_cannot_use_admin_api(self):
        self.login()
        self.assertEqual(self.client.get("/api/v1/admin/users/").status_code, 403)
        r = self.client.post(f"/api/v1/admin/users/{self.user.id}/roles/", {"role": "admin"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_admin_can_grant_teacher_but_not_admin(self):
        roles.grant(self.other, Role.ADMIN)
        self.login(self.other)
        r = self.client.post(f"/api/v1/admin/users/{self.user.id}/roles/", {"role": "teacher"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("teacher", r.data["roles"])
        r = self.client.post(f"/api/v1/admin/users/{self.user.id}/roles/", {"role": "admin"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertTrue(AuditLog.objects.filter(action="role.grant", target_id=str(self.user.id)).exists())

    def test_last_super_admin_cannot_be_removed(self):
        roles.grant(self.other, Role.SUPER_ADMIN)
        with self.assertRaises(roles.RoleError):
            roles.revoke(self.other, Role.SUPER_ADMIN)

    def test_content_manager_can_edit_content_student_cannot(self):
        self.login()
        r = self.client.patch(f"/api/v1/courses/{self.course.slug}/", {"title_bn": "নতুন"}, format="json")
        self.assertEqual(r.status_code, 403)
        roles.grant(self.user, Role.CONTENT_MANAGER)
        self.client.force_authenticate(User.objects.get(pk=self.user.pk))
        r = self.client.patch(f"/api/v1/courses/{self.course.slug}/", {"title_bn": "নতুন"}, format="json")
        self.assertEqual(r.status_code, 200)


class PrivacyTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def _png(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (800, 600), (10, 120, 90)).save(buf, format="PNG")
        return SimpleUploadedFile("me.png", buf.getvalue(), content_type="image/png")

    def test_profile_photo_is_resized_private_and_validated(self):
        self.login()
        r = self.client.post("/api/v1/profiles/me/photo/", {"photo": self._png()}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["photo_url"].startswith("/api/v1/profiles/me/photo/"))
        img = self.client.get("/api/v1/profiles/me/photo/")
        self.assertEqual(img.status_code, 200)
        from PIL import Image
        self.assertLessEqual(max(Image.open(io.BytesIO(b"".join(img.streaming_content))).size), 512)
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        self.assertEqual(self.client.post("/api/v1/profiles/me/photo/", {"photo": bad}, format="multipart").status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get("/api/v1/profiles/me/photo/").status_code, 404)

    def test_export_contains_own_data_only(self):
        self.login()
        self.client.post("/api/v1/progress/notes/", {"title": "নোট", "body": "আমার গোপন নোট"}, format="json")
        r = self.client.get("/api/v1/users/me/export/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        data = json.loads(r.content)
        self.assertEqual(data["account"]["username"], "karim")
        self.assertEqual(data["notes"][0]["body"], "আমার গোপন নোট")
        self.assertNotIn("password", json.dumps(data))

    def test_delete_account_then_purge(self):
        self.login()
        tokens = self.client.post("/api/v1/auth/login/", {"login": "karim", "password": "Str0ng-pass-123"}, format="json").data
        self.assertEqual(self.client.post("/api/v1/users/me/delete/", {"confirm": "DELETE", "password": "wrong"},
                                          format="json").status_code, 400)
        r = self.client.post("/api/v1/users/me/delete/", {"confirm": "DELETE", "password": "Str0ng-pass-123"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post("/api/v1/auth/login/", {"login": "karim", "password": "Str0ng-pass-123"},
                                          format="json").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]},
                                          format="json").status_code, 401)
        call_command("purge_deleted_accounts", stdout=io.StringIO())
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())          # still in grace period
        User.objects.filter(pk=self.user.pk).update(deletion_requested_at=timezone.now() - timedelta(days=31))
        call_command("purge_deleted_accounts", stdout=io.StringIO())
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertTrue(AuditLog.objects.filter(action="account.deletion_requested", actor__isnull=True).exists())


@override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="", DEBUG=False)
class EmailNotConfiguredTests(ApiTestCase):
    """Production without SMTP settings: registration still works, code requests say e-mail is unavailable."""

    def test_register_succeeds_without_email_settings(self):
        r = self.client.post("/api/v1/auth/register/", {"email": "new@example.com", "password": "Lerner-pass-2026"},
                             format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertIn("access", r.data)
        self.assertTrue(User.objects.filter(email="new@example.com").exists())

    def test_verify_request_reports_email_unavailable(self):
        self.login()
        r = self.client.post("/api/v1/auth/verify/request/", {"channel": "email"}, format="json")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.data["error"]["code"], "email_unavailable")

    @override_settings(EMAIL_HOST="smtp.invalid")
    def test_smtp_failure_does_not_fail_registration(self):
        with mock.patch("accounts.messaging.send_mail", side_effect=OSError("connection refused")):
            r = self.client.post("/api/v1/auth/register/", {"email": "n2@example.com", "password": "Lerner-pass-2026"},
                                 format="json")
        self.assertEqual(r.status_code, 201, r.data)


class GuestAccessTests(ApiTestCase):
    @override_settings(GUEST_ACCESS_ENABLED=False)
    def test_guest_access_off_by_default(self):
        self.assertEqual(self.client.post("/api/v1/auth/guest/").status_code, 404)

    @override_settings(GUEST_ACCESS_ENABLED=True)
    def test_guest_gets_a_working_session(self):
        r = self.client.post("/api/v1/auth/guest/")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["user"]["is_guest"])
        self.assertFalse(r.data["user"]["has_password"])
        self.assertFalse(r.data["user"]["is_staff"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        me = self.client.get("/api/v1/users/me/")
        self.assertEqual(me.status_code, 200)
        self.assertTrue(me.data["is_guest"])
        self.assertEqual(self.client.get("/api/v1/progress/dashboard/").status_code, 200)
        # each call is a separate guest
        self.client.credentials()
        r2 = self.client.post("/api/v1/auth/guest/")
        self.assertNotEqual(r.data["user"]["id"], r2.data["user"]["id"])

    def test_registered_user_is_not_guest(self):
        self.login()
        self.assertFalse(self.client.get("/api/v1/users/me/").data["is_guest"])
