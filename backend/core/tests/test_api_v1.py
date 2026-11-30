"""API v1 contract: versioned paths, one error envelope, OpenAPI schema, ETags."""
from django.test import override_settings

from core.tests.base import ApiTestCase


class ErrorEnvelopeTests(ApiTestCase):
    def assertEnvelope(self, r, status, code):
        self.assertEqual(r.status_code, status, r.data)
        self.assertEqual(set(r.data), {"error"})
        self.assertEqual(r.data["error"]["code"], code)
        self.assertTrue(r.data["error"]["message_bn"])

    def test_unauthenticated(self):
        self.assertEnvelope(self.client.get("/api/v1/users/me/"), 401, "not_authenticated")

    def test_not_found(self):
        self.login()
        self.assertEnvelope(self.client.get("/api/v1/lessons/999999/"), 404, "not_found")

    def test_permission_denied_keeps_bengali_reason(self):
        self.login()
        r = self.client.patch(f"/api/v1/lessons/{self.lesson.id}/", {"title_bn": "x"}, format="json")
        self.assertEnvelope(r, 403, "permission_denied")
        self.assertIn("পাঠ", r.data["error"]["message_bn"])

    def test_validation_errors_have_fields_and_bengali_summary(self):
        r = self.client.post("/api/v1/auth/register/", {"password": "Learn-Arabic-2026"}, format="json")
        self.assertEnvelope(r, 400, "validation_error")
        self.assertIn("email", r.data["error"]["fields"])
        self.assertEqual(r.data["error"]["message_bn"], r.data["error"]["fields"]["email"][0])

    def test_throttled_has_retry_after(self):
        codes = []
        for _ in range(12):
            r = self.client.post("/api/v1/auth/login/", {"login": "karim", "password": "bad"}, format="json")
            codes.append(r.status_code)
        self.assertEnvelope(r, 429, "throttled")
        self.assertGreater(r.data["error"]["retry_after"], 0)

    def test_old_unversioned_paths_are_gone(self):
        self.login()
        self.assertEqual(self.client.get("/api/curriculum/courses/").status_code, 404)
        self.assertEqual(self.client.get("/api/health/").status_code, 200)   # kept for uptime monitors
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 200)


class ContractTests(ApiTestCase):
    def test_route_ordering_specific_before_slug(self):
        self.login()
        self.assertEqual(self.client.get("/api/v1/books/editions/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/vocabulary/saved/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/exams/attempts/").status_code, 200)

    def test_etag_and_conditional_get(self):
        self.login()
        r = self.client.get(f"/api/v1/lessons/{self.lesson.id}/")
        etag = r.headers.get("ETag")
        self.assertTrue(etag)
        r2 = self.client.get(f"/api/v1/lessons/{self.lesson.id}/", HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(r2.status_code, 304)

    def test_schema_served_in_debug_and_lists_auth_endpoints(self):
        with override_settings(DEBUG=True):
            r = self.client.get("/api/v1/schema/", HTTP_ACCEPT="application/json")
        self.assertEqual(r.status_code, 200)
        import json
        schema = json.loads(r.content)
        for path in ["/api/v1/auth/login/", "/api/v1/auth/register/", "/api/v1/lessons/{id}/",
                     "/api/v1/exercises/questions/{id}/check/", "/api/v1/vocabulary/saved/"]:
            self.assertIn(path, schema["paths"])
        self.assertIn("Error", schema["components"]["schemas"])


class OpsTests(ApiTestCase):
    """Milestone 13: readiness endpoint and ops_check."""

    def test_readiness_endpoint(self):
        r = self.client.get("/api/v1/health/ready/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok", "checks": {"database": True, "cache": True, "disk": True}})

    def test_readiness_fails_when_a_check_fails(self):
        from unittest import mock

        from core import ops
        with mock.patch.dict(ops.READINESS, {"database": lambda: (_ for _ in ()).throw(RuntimeError("db down"))}):
            r = self.client.get("/api/v1/health/ready/")
        self.assertEqual((r.status_code, r.json()["checks"]["database"]), (503, False))
        self.assertNotIn("db down", r.content.decode())  # no internals leaked

    def test_ops_check_reports_backup_age_and_errors(self):
        import io
        import os
        import tempfile
        import time
        from pathlib import Path

        from django.core.management import call_command
        from django.core.management.base import CommandError

        from core.ops import recent_errors
        with tempfile.TemporaryDirectory() as d:
            old = Path(d) / "db-20200101-000000.dump"
            old.write_text("x")
            os.utime(old, (time.time() - 3 * 86400, time.time() - 3 * 86400))
            out = io.StringIO()
            with self.assertRaises(CommandError):
                call_command("ops_check", "--backup-dir", d, stdout=out)
            self.assertIn("FAIL backup", out.getvalue())
            log = Path(d) / "errors.log"
            now = time.strftime("%Y-%m-%d %H:%M:%S")
            log.write_text(f"{now},1 WARNING django.request: Not Found: /x\n{now},2 ERROR django.request: Internal Server Error: /y\n",
                           encoding="utf-8")
            self.assertEqual(recent_errors(log), 1)  # warnings (404s) do not count

    def test_expected_503_is_not_logged_as_error(self):
        import logging

        from core.logging_filters import SkipExpected503
        f = SkipExpected503()
        rec = logging.LogRecord("django.request", logging.ERROR, __file__, 1, "x", None, None)
        rec.status_code = 503
        self.assertFalse(f.filter(rec))
        rec.status_code = 500
        self.assertTrue(f.filter(rec))
