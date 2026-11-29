import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from core.tests.base import ApiTestCase
from courses.models import Chapter, Lesson, Unit
from culture.models import CulturalTopic
from saudi_arabic.models import ArabicExpression


class CurriculumTests(ApiTestCase):
    def test_learner_reads_but_cannot_edit_shared_content(self):
        self.login()
        self.assertEqual(self.client.get("/api/curriculum/courses/").status_code, 200)
        r = self.client.post("/api/curriculum/courses/", {"track": "saudi", "slug": "x", "title_bn": "x"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.patch(f"/api/curriculum/lessons/{self.lesson.id}/", {"title_bn": "hack"},
                                           format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/curriculum/lessons/{self.lesson.id}/").status_code, 403)

    def test_course_detail_shows_progress_and_counts(self):
        self.login()
        r = self.client.get(f"/api/curriculum/courses/{self.course.slug}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["lesson_count"], 1)
        self.assertEqual(r.data["units"][0]["chapters"][0]["lessons"][0]["status"], "not_started")

    def test_lesson_detail_includes_vocab_exercises_and_navigation(self):
        self.login()
        r = self.client.get(f"/api/curriculum/lessons/{self.lesson.id}/")
        self.assertEqual(r.data["vocabulary"][0]["arabic"], "كِتَاب")
        self.assertEqual(r.data["exercises"][0]["question_count"], 2)
        self.assertEqual(r.data["course"]["slug"], "madinah-companion")

    def test_learner_textbook_reference_lessons_are_private(self):
        self.login()
        r = self.client.post("/api/curriculum/lessons/", {
            "chapter": self.chapter.id, "title_bn": "বই ১ পাঠ ১", "explanation_bn": "আমার নোট",
            "source_reference": "Book 1, Lesson 1, p. 1"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        lesson_id = r.data["id"]
        self.assertEqual(Lesson.objects.get(id=lesson_id).created_by, self.user)
        self.assertEqual(self.client.patch(f"/api/curriculum/lessons/{lesson_id}/", {"title_bn": "নতুন"},
                                           format="json").status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/curriculum/lessons/{lesson_id}/").status_code, 404)
        course = self.client.get(f"/api/curriculum/courses/{self.course.slug}/").data
        self.assertEqual(course["lesson_count"], 1)
        self.assertNotIn(lesson_id, [l["id"] for u in course["units"] for c in u["chapters"] for l in c["lessons"]])

    def test_reference_requires_source_and_textbook_track(self):
        self.login()
        r = self.client.post("/api/curriculum/lessons/", {"chapter": self.chapter.id, "title_bn": "x",
                                                          "explanation_bn": "y"}, format="json")
        self.assertEqual(r.status_code, 400)
        saudi_course = self.course.__class__.objects.create(track="saudi", slug="s", title_bn="s", status="published")
        saudi = Chapter.objects.create(unit=Unit.objects.create(course=saudi_course, slug="s", title_bn="s"),
                                       slug="s", title_bn="s")
        r = self.client.post("/api/curriculum/lessons/", {"chapter": saudi.id, "title_bn": "x", "explanation_bn": "y",
                                                          "source_reference": "z"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_expression_requires_an_equivalent(self):
        self.login(self.staff)
        r = self.client.post("/api/curriculum/expressions/", {
            "situation": "greetings", "arabic": "هلا", "pronunciation_bn": "হালা", "meaning_bn": "হ্যালো"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_vocabulary_search_by_bengali(self):
        self.login()
        r = self.client.get("/api/curriculum/vocabulary/?search=বই")
        self.assertEqual(r.data["count"], 1)

    def test_legal_topic_verification_flag(self):
        CulturalTopic.objects.create(slug="law", kind="legal", category="laws", title_bn="আইন", body_bn="x", status="published",
                                     source_url="https://www.my.gov.sa")
        self.login()
        r = self.client.get("/api/curriculum/culture/law/")
        self.assertFalse(r.data["is_verified"])

    def test_saudi_expression_lists_filter_by_situation(self):
        ArabicExpression.objects.create(situation="shopping", arabic="بكم هذا", pronunciation_bn="বিকাম হাদা", status="published",
                                        meaning_bn="দাম কত", saudi_equivalent="بكم هذا")
        self.login()
        r = self.client.get("/api/curriculum/expressions/?situation=shopping")
        self.assertEqual(r.data["count"], 1)


class PageUploadTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def _file(self):
        return SimpleUploadedFile("page.png", b"\x89PNG\r\n\x1a\nfake", content_type="image/png")

    def test_upload_requires_ownership_confirmation_and_is_private(self):
        self.login()
        r = self.client.post("/api/curriculum/page-uploads/", {"lesson": self.lesson.id, "image": self._file()},
                             format="multipart")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/curriculum/page-uploads/", {"lesson": self.lesson.id, "image": self._file(),
                                                               "ownership_confirmed": "true", "page_number": 3},
                             format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotIn("image", r.data)
        file_url = r.data["file_url"]
        self.assertEqual(self.client.get(file_url).status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(file_url).status_code, 404)
        self.assertEqual(self.client.get("/api/curriculum/page-uploads/").data["count"], 0)

    def test_rejects_disallowed_file_type(self):
        self.login()
        bad = SimpleUploadedFile("x.exe", b"MZ", content_type="application/octet-stream")
        r = self.client.post("/api/curriculum/page-uploads/", {"lesson": self.lesson.id, "image": bad,
                                                               "ownership_confirmed": "true"}, format="multipart")
        self.assertEqual(r.status_code, 400)
