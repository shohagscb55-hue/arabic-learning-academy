"""Public (no login) API used by the website's SEO pages and the app's guest mode."""
import json
from unittest import mock

from django.test import override_settings

from core.models import PublishStatus
from core.tests.base import ApiTestCase
from courses.models import Course, Lesson, LessonTranslation
from culture.models import CulturalTopic
from saudi_arabic.models import ArabicExpression


class PublicApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.draft = Lesson.objects.create(chapter=self.chapter, status=PublishStatus.DRAFT, slug="draft",
                                           title_bn="খসড়া", explanation_bn="x", order=2)
        self.private = Lesson.objects.create(chapter=self.chapter, status=PublishStatus.PUBLISHED, slug="mine",
                                             title_bn="আমার পাঠ", explanation_bn="x", order=3, created_by=self.user,
                                             source_reference="বই ১, পাঠ ২")
        Course.objects.create(track="saudi", slug="hidden", title_bn="লুকানো", status=PublishStatus.DRAFT)

    def test_no_login_needed_and_bad_token_ignored(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        r = self.client.get("/api/v1/public/courses/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([c["slug"] for c in r.data], ["madinah-companion"])  # draft course hidden
        self.assertEqual(r.data[0]["lesson_count"], 1)                           # no draft / private lessons
        self.assertIn("public", r.headers["Cache-Control"])

    def test_course_outline_only_shared_published_lessons(self):
        r = self.client.get("/api/v1/public/courses/madinah-companion/")
        lessons = r.data["units"][0]["chapters"][0]["lessons"]
        self.assertEqual([lsn["slug"] for lsn in lessons], ["hadha"])
        self.assertNotIn("status", lessons[0])
        self.assertEqual(self.client.get("/api/v1/public/courses/hidden/").status_code, 404)

    def test_lesson_detail_hides_drafts_private_and_answers(self):
        r = self.client.get(f"/api/v1/public/lessons/{self.lesson.id}/")
        self.assertEqual(r.status_code, 200)
        body = json.dumps(r.data, ensure_ascii=False)
        self.assertNotIn("هَذِهِ", body)            # answer options never leave the server
        self.assertNotIn("is_correct", body)
        self.assertEqual(r.data["exercise_count"], 1)
        self.assertEqual(r.data["vocabulary"][0]["arabic"], "كِتَاب")
        for lesson in (self.draft, self.private):
            self.assertEqual(self.client.get(f"/api/v1/public/lessons/{lesson.id}/").status_code, 404)

    def test_language_fallback_is_reported(self):
        r = self.client.get(f"/api/v1/public/lessons/{self.lesson.id}/?lang=en")
        self.assertEqual(r.data["title"], "This")
        self.assertEqual((r.data["explanation"], r.data["explanation_language"]), ("ব্যাখ্যা", "bn"))
        self.assertFalse(r.data["has_translation"])
        LessonTranslation.objects.create(lesson=self.lesson, language="ar", title="هذا", explanation="شرح")
        r = self.client.get(f"/api/v1/public/lessons/{self.lesson.id}/", HTTP_ACCEPT_LANGUAGE="ar")
        self.assertEqual((r.data["explanation"], r.data["explanation_language"]), ("شرح", "ar"))
        self.assertEqual(r.data["available_languages"], ["ar", "bn"])

    def test_culture_and_saudi(self):
        CulturalTopic.objects.create(slug="majlis", category="majlis", title_bn="মজলিস", body_bn="…",
                                     status=PublishStatus.PUBLISHED)
        CulturalTopic.objects.create(slug="draft-topic", category="food", title_bn="খসড়া", body_bn="…")
        ArabicExpression.objects.create(situation="greetings", arabic="هلا", pronunciation_bn="হালা",
                                        meaning_bn="স্বাগতম", saudi_equivalent="هلا", status=PublishStatus.PUBLISHED)
        self.assertEqual([t["slug"] for t in self.client.get("/api/v1/public/culture/topics/").data], ["majlis"])
        self.assertEqual(self.client.get("/api/v1/public/culture/topics/majlis/").data["body_language"], "bn")
        self.assertEqual(self.client.get("/api/v1/public/culture/topics/draft-topic/").status_code, 404)
        self.assertEqual(len(self.client.get("/api/v1/public/saudi/expressions/").data), 1)

    def test_write_methods_not_allowed(self):
        self.assertEqual(self.client.post("/api/v1/public/courses/", {}).status_code, 405)


@override_settings(WEB_REVALIDATE_URL="http://web.test/api/revalidate", WEB_REVALIDATE_SECRET="s3cret")
class RevalidationTests(ApiTestCase):
    def test_publishing_content_pings_the_website_once(self):
        from core import revalidate
        with mock.patch.object(revalidate, "_post") as post, \
                mock.patch.object(revalidate, "DEBOUNCE_SECONDS", 0.05), \
                self.captureOnCommitCallbacks(execute=True):
            self.lesson.title_bn = "নতুন"
            self.lesson.save()           # also mirrors the translation row: two saves, one ping
        revalidate._timer.join(1)
        post.assert_called_once()

    @override_settings(WEB_REVALIDATE_URL="")
    def test_disabled_without_url(self):
        with self.captureOnCommitCallbacks() as callbacks:
            self.lesson.save()
        self.assertEqual(callbacks, [])
