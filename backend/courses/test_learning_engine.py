"""Milestone 6: content files, lesson blocks, textbook TOC tooling, revision."""
import json
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from audio.models import AudioResource
from core.models import PublishStatus
from core.tests.base import ApiTestCase
from courses.blocks import lesson_languages
from courses.content_io import export_all, import_all
from courses.models import Chapter, Lesson, LessonBlock, LessonBlockTranslation
from examinations.models import QuestionReview, QuestionResponse
from progress.models import LearningProgress
from textbooks.models import Book, BookEdition, BookVolume, TocEntry
from textbooks.toc import import_toc
from vocabulary.models import SavedWord, Vocabulary

STARTER = Path(settings.BASE_DIR) / "content" / "starter"


class StarterContentTests(TestCase):
    """The starter files are the only source of shared content: they must import and round-trip exactly."""

    @classmethod
    def setUpTestData(cls):
        cls.counts = import_all(STARTER)

    def test_counts(self):
        self.assertEqual(Lesson.objects.filter(created_by__isnull=True).count(), 49)
        self.assertEqual(Vocabulary.objects.count(), 235)
        self.assertEqual(self.counts["expressions"], 85)  # 78 published + 7 regional forms in review (milestone 7)
        self.assertEqual(self.counts["questions"], 465)
        self.assertEqual(self.counts["topics"], 13)
        self.assertEqual(LessonBlock.objects.count(), 189)  # + one Saudi dialogue block per situation (milestone 7)

    def test_round_trip_is_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = export_all(Path(tmp))
            # Compare with normalized line endings: a Windows checkout may still have CRLF.
            def text(p):
                return p.read_bytes().replace(b"\r\n", b"\n")
            different = [f for f in files + ["manifest.json"] if text(STARTER / f) != text(Path(tmp) / f)]
        self.assertEqual(different, [])

    def test_reimport_keeps_learner_history_and_audio(self):
        user = self._user()
        word = Vocabulary.objects.first()
        lesson = word.lesson
        audio = AudioResource.objects.create(vocabulary=word, file="audio/x.mp3", purpose="main")
        SavedWord.objects.create(user=user, vocabulary=word)
        LearningProgress.objects.create(user=user, lesson=lesson, status="completed")
        question = lesson.exercises.first().questions.first()
        QuestionResponse.objects.create(user=user, question=question, is_correct=False)
        ids = (word.id, lesson.id, question.id)

        counts = import_all(STARTER)  # second run: updates in place

        self.assertEqual(counts["lessons"], 49)
        self.assertEqual(Lesson.objects.filter(created_by__isnull=True).count(), 49)
        self.assertEqual((Vocabulary.objects.get(id=ids[0]).id, Lesson.objects.get(id=ids[1]).id), ids[:2])
        self.assertTrue(QuestionResponse.objects.filter(question_id=ids[2]).exists())
        self.assertEqual(AudioResource.objects.get(id=audio.id).vocabulary_id, word.id)
        self.assertEqual(SavedWord.objects.filter(user=user).count(), 1)
        self.assertEqual(LearningProgress.objects.filter(user=user).count(), 1)

    def test_bad_reference_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            export_all(Path(tmp))
            path = Path(tmp) / "culture.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["topics"][0]["title_bn"] = "বদলানো"
            data["topics"][0]["key_phrases"] = [{"situation": "greetings", "arabic": "নেই"}]
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(Exception):
                import_all(Path(tmp))
        self.assertFalse(Lesson.objects.none().exists())
        from culture.models import CulturalTopic
        self.assertFalse(CulturalTopic.objects.filter(title_bn="বদলানো").exists())

    def test_seed_content_uses_files(self):
        call_command("seed_content", stdout=open("nul" if Path("nul").exists() else "/dev/null", "w"))
        self.assertEqual(Lesson.objects.filter(created_by__isnull=True).count(), 49)

    def _user(self):
        from django.contrib.auth import get_user_model
        return get_user_model().objects.create_user("learner", "l@example.com", "Str0ng-pass-123")


class BlockApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.text = LessonBlock.objects.create(lesson=self.lesson, order=0, kind="text", title_bn="শিরোনাম", body_bn="বাংলা ব্যাখ্যা")
        self.words = LessonBlock.objects.create(lesson=self.lesson, order=1, kind="vocabulary", title_bn="শব্দ")
        self.words.vocabulary.set([self.word])
        self.ex = LessonBlock.objects.create(lesson=self.lesson, order=2, kind="exercise", exercise=self.exercise)

    def test_student_lesson_has_blocks(self):
        self.login()
        r = self.client.get(f"/api/v1/lessons/{self.lesson.id}/")
        self.assertEqual([b["kind"] for b in r.data["blocks"]], ["text", "vocabulary", "exercise"])
        self.assertEqual(r.data["blocks"][1]["vocabulary"][0]["arabic"], "كِتَاب")
        self.assertEqual(r.data["blocks"][2]["exercise"]["question_count"], 2)
        self.assertNotIn("is_correct", json.dumps(r.data))

    def test_public_lesson_blocks_and_languages(self):
        r = self.client.get(f"/api/v1/public/lessons/{self.lesson.id}/?lang=en")
        self.assertEqual(r.data["blocks"][0]["body_language"], "bn")
        self.assertEqual(r.data["available_languages"], ["bn"])
        LessonBlockTranslation.objects.update_or_create(block=self.text, language="en",
                                                        defaults={"title": "Title", "body": "English"})
        self.assertEqual(lesson_languages(Lesson.objects.prefetch_related("blocks__translations", "translations")
                                          .get(id=self.lesson.id)), ["bn"])  # the intro is still Bengali-only
        self.lesson.translations.filter(language="en").update(explanation="Introduction")
        self.assertEqual(lesson_languages(Lesson.objects.prefetch_related("blocks__translations", "translations")
                                          .get(id=self.lesson.id)), ["bn", "en"])
        r = self.client.get(f"/api/v1/public/lessons/{self.lesson.id}/?lang=en")
        self.assertEqual((r.data["blocks"][0]["body"], r.data["blocks"][0]["body_language"]), ("English", "en"))
        self.assertTrue(r.data["has_translation"])

    def test_revision_block_lists_earlier_words(self):
        later = Lesson.objects.create(chapter=self.chapter, status=PublishStatus.PUBLISHED, slug="later",
                                      title_bn="পরে", order=5)
        block = LessonBlock.objects.create(lesson=later, kind="revision", title_bn="রিভিশন", body_bn="আবার দেখুন")
        block.review_lessons.set([self.lesson])
        self.login()
        review = self.client.get(f"/api/v1/lessons/{later.id}/").data["blocks"][0]["review"]
        self.assertEqual((review[0]["id"], review[0]["words"][0]["arabic"]), (self.lesson.id, "كِتَاب"))

    def test_blocks_write_only_for_content_roles(self):
        self.login()
        payload = {"lesson": self.lesson.id, "kind": "tip", "body_bn": "টিপ", "order": 9}
        self.assertEqual(self.client.post("/api/v1/lesson-blocks/", payload, format="json").status_code, 403)
        self.login(self.staff)
        self.assertEqual(self.client.post("/api/v1/lesson-blocks/", payload, format="json").status_code, 201)
        bad = self.client.post("/api/v1/lesson-blocks/", {"lesson": self.lesson.id, "kind": "text", "body_bn": ""}, format="json")
        self.assertEqual(bad.data["error"]["code"], "validation_error")
        no_ref = self.client.post("/api/v1/lesson-blocks/", {"lesson": self.lesson.id, "kind": "dialogue"}, format="json")
        self.assertIn("dialogue", no_ref.data["error"]["fields"])

    def test_lesson_detail_query_count_is_bounded(self):
        self.login()
        for i in range(5):
            b = LessonBlock.objects.create(lesson=self.lesson, order=10 + i, kind="vocabulary")
            b.vocabulary.set([self.word])
        with self.assertNumQueries(self._queries_for_lesson()):
            self.client.get(f"/api/v1/lessons/{self.lesson.id}/")

    def _queries_for_lesson(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.client.get(f"/api/v1/lessons/{self.lesson.id}/")  # warm-up: per-user caches (roles) are filled once
        with CaptureQueriesContext(connection) as ctx:
            self.client.get(f"/api/v1/lessons/{self.lesson.id}/")
        b = LessonBlock.objects.create(lesson=self.lesson, order=99, kind="vocabulary")
        b.vocabulary.set([self.word])
        return len(ctx.captured_queries)  # one more block must not add queries


class TocTests(ApiTestCase):
    CSV = ("volume,part,number,title_ar,title_bn,page_start,page_end\n"
           "# 1,,,(volume: Book 1),,,\n"
           "1,,1,الدرس الأول,প্রথম পাঠ,1,8\n"
           "1,,2,الدرس الثاني,,9,15\n")

    def setUp(self):
        super().setUp()
        self.book = Book.objects.create(series="madinah", slug="madinah-arabic-course", title_en="Madinah",
                                        title_ar="المدينة", title_bn="মদিনা")
        self.edition = BookEdition.objects.create(book=self.book, name="Test edition")
        self.volume = BookVolume.objects.create(book=self.book, edition=self.edition, number=1, title_en="Book 1",
                                                title_bn="বই ১")
        self.course.book = self.book
        self.course.save()

    def test_import_validates_and_is_idempotent(self):
        report = import_toc(self.book, self.CSV)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual((report.created, report.updated), (2, 0))
        report = import_toc(self.book, self.CSV)
        self.assertEqual((report.created, report.updated), (0, 2))
        self.assertEqual(TocEntry.objects.get(number=1).reference(), "Book 1, Lesson 1 (pp. 1–8)")

    def test_import_rejects_bad_rows(self):
        bad = self.CSV + "1,,2,مكرر,,16,20\n2,,1,خطأ,,1,2\n1,,3,,,30,25\n"
        report = import_toc(self.book, bad)
        self.assertFalse(report.ok)
        text = " ".join(report.errors)
        for needle in ("appears twice", "no volume 2", "title_ar", "page_end 25 is before"):
            self.assertIn(needle, text)
        self.assertEqual(TocEntry.objects.count(), 0)  # nothing imported

    def test_import_command_and_template(self):
        import io
        out = io.StringIO()
        call_command("toc_template", self.book.slug, stdout=out)
        self.assertIn("volume,part,number,title_ar", out.getvalue())
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(self.CSV)
        call_command("import_toc", self.book.slug, f.name, stdout=io.StringIO())
        self.assertEqual(TocEntry.objects.count(), 2)
        Path(f.name).unlink()

    def test_verify_flow_and_learner_reference(self):
        import_toc(self.book, self.CSV)
        entry = TocEntry.objects.get(number=2)
        self.login()  # learner
        own = {"chapter": self.chapter.id, "toc_entry": entry.id}
        r = self.client.post("/api/v1/lessons/", own, format="json")
        self.assertEqual(r.status_code, 400)  # not verified yet
        self.assertIn("toc_entry", r.data["error"]["fields"])
        self.assertEqual(self.client.post(f"/api/v1/books/editions/{self.edition.id}/verify-toc/",
                                          {"verified": True}, format="json").status_code, 403)

        self.login(self.staff)
        r = self.client.post(f"/api/v1/books/editions/{self.edition.id}/verify-toc/", {"verified": True}, format="json")
        self.assertEqual((r.status_code, r.data["toc_verified"]), (200, True))
        self.assertEqual(len(self.client.get("/api/v1/books/toc/?verified=true").data), 2)

        self.login()
        r = self.client.post("/api/v1/lessons/", own, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        lesson = Lesson.objects.get(id=r.data["id"])
        self.assertEqual((lesson.source_reference, lesson.title_ar, lesson.book_volume_id, lesson.created_by_id),
                         ("Book 1, Lesson 2 (pp. 9–15)", "الدرس الثاني", self.volume.id, self.user.id))

        # Any edit withdraws verification until it is checked again.
        self.login(self.staff)
        self.client.patch(f"/api/v1/books/toc/{entry.id}/", {"page_end": 16}, format="json")
        self.edition.refresh_from_db()
        self.assertIsNone(self.edition.toc_verified_at)

    def test_cannot_verify_empty_toc(self):
        self.login(self.staff)
        r = self.client.post(f"/api/v1/books/editions/{self.edition.id}/verify-toc/", {"verified": True}, format="json")
        self.assertEqual((r.status_code, r.data["error"]["code"]), (400, "toc_incomplete"))


class RevisionTests(ApiTestCase):
    def check(self, question, text):
        return self.client.post(f"/api/v1/exercises/questions/{question.id}/check/", {"response_text": text}, format="json")

    def test_wrong_answer_enters_revision_and_climbs_boxes(self):
        self.login()
        self.assertFalse(self.check(self.typed, "ভুল").data["is_correct"])
        review = QuestionReview.objects.get(user=self.user, question=self.typed)
        self.assertEqual((review.box, review.lapses), (1, 1))
        self.assertEqual(self.client.get("/api/v1/revision/").data["due_questions"], 0)  # due tomorrow

        today = timezone.localdate()
        boxes = []
        for day in (1, 2, 4, 8, 16):  # answer correctly whenever it is due
            QuestionReview.objects.filter(pk=review.pk).update(due_date=today)
            data = self.client.get("/api/v1/revision/").data
            self.assertEqual(data["due_questions"], 1, day)
            self.assertEqual(data["questions"][0]["question"]["id"], self.typed.id)
            self.assertNotIn("answers", data["questions"][0]["question"])
            self.assertTrue(self.check(self.typed, "كتاب").data["is_correct"])
            review.refresh_from_db()
            boxes.append((review.box, review.mastered_at is not None))
        self.assertEqual(boxes, [(2, False), (3, False), (4, False), (5, False), (5, True)])
        QuestionReview.objects.filter(pk=review.pk).update(due_date=today)
        self.assertEqual(self.client.get("/api/v1/revision/").data["due_questions"], 0)  # mastered: never due
        self.assertEqual(self.client.get("/api/v1/revision/").data["mastered"], 1)

    def test_early_correct_answer_does_not_advance(self):
        self.login()
        self.check(self.typed, "ভুল")
        self.check(self.typed, "كتاب")  # same day, not yet due
        self.assertEqual(QuestionReview.objects.get(question=self.typed).box, 1)

    def test_correct_first_time_is_not_scheduled_and_wrong_again_resets(self):
        self.login()
        self.check(self.mcq, "")  # ignore; mcq needs answer_id
        QuestionReview.objects.all().delete()
        self.client.post(f"/api/v1/exercises/questions/{self.mcq.id}/check/", {"answer_id": self.mcq_right.id}, format="json")
        self.assertFalse(QuestionReview.objects.exists())
        self.check(self.typed, "ভুল")
        QuestionReview.objects.update(box=4)
        self.check(self.typed, "আবার ভুল")
        self.assertEqual(QuestionReview.objects.get(question=self.typed).box, 1)
        self.assertEqual(QuestionReview.objects.get(question=self.typed).lapses, 2)

    def test_exam_answers_feed_revision_and_other_users_are_separate(self):
        from examinations.models import Exam
        exam = Exam.objects.create(title_bn="পরীক্ষা")
        exam.questions.set([self.typed])
        self.login()
        attempt = self.client.post(f"/api/v1/exams/{exam.id}/start/").data
        self.client.post(f"/api/v1/exams/attempts/{attempt['id']}/submit/",
                         {"answers": [{"question": self.typed.id, "response_text": "ভুল"}]}, format="json")
        self.assertTrue(QuestionReview.objects.filter(user=self.user, question=self.typed).exists())
        QuestionReview.objects.update(due_date=timezone.localdate() - timedelta(days=1))
        self.login(self.other)
        self.assertEqual(self.client.get("/api/v1/revision/").data["due_questions"], 0)

    def test_revision_hides_questions_of_lessons_no_longer_visible(self):
        self.login()
        self.check(self.typed, "ভুল")
        QuestionReview.objects.update(due_date=timezone.localdate())
        self.lesson.status = PublishStatus.DRAFT
        self.lesson.save()
        self.assertEqual(self.client.get("/api/v1/revision/").data["due_questions"], 0)


__all__ = ["APIClient", "Chapter", "Role", "mock"]
