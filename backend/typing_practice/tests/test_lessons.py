from decimal import Decimal

from django.urls import reverse

from core.tests.base import ApiTestCase
from typing_practice.models import TypingLesson, TypingProgress, TypingSession


class LessonTests(ApiTestCase):
    def test_course_has_eight_levels_in_order(self):
        res = self.client.get(reverse("typing-lessons"))
        self.assertEqual(res.status_code, 200)
        rows = res.json()
        self.assertEqual(sorted({r["level"] for r in rows}), list(range(1, 9)))
        self.assertEqual([(r["level"], r["order"]) for r in rows], sorted((r["level"], r["order"]) for r in rows))
        self.assertTrue(all(r["progress"] is None for r in rows))
        free = [r for r in rows if r["level"] == 8]
        self.assertEqual(free[0]["target_text"], "")

    def test_content_is_complete(self):
        for lesson in TypingLesson.objects.filter(level__in=[3, 4, 5, 6, 7]):
            self.assertTrue(lesson.bengali_pronunciation and lesson.bengali_meaning, lesson)
            if lesson.level <= 5:  # word lists: one pronunciation and one meaning per word
                n = len(lesson.target_text.split())
                self.assertEqual(len(lesson.bengali_pronunciation.split(" — ")), n, lesson)
                self.assertEqual(len(lesson.bengali_meaning.split(" — ")), n, lesson)
        alphabet = TypingLesson.objects.get(level=1, order=5)
        self.assertEqual(len(alphabet.target_text.split()), 28)
        self.assertEqual(len(alphabet.bengali_pronunciation.split()), 28)

    def test_inactive_lesson_is_hidden(self):
        lesson = TypingLesson.objects.first()
        lesson.is_active = False
        lesson.save()
        self.assertEqual(self.client.get(reverse("typing-lesson", args=[lesson.pk])).status_code, 404)


class SessionTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.lesson = TypingLesson.objects.get(level=4, order=1)
        self.login()

    def send(self, **kw):
        body = {"mode": "lesson", "lesson": self.lesson.pk, "duration_seconds": 60, "total_characters": 30,
                "correct_characters": 25, "incorrect_characters": 5, "finished": True, **kw}
        return self.client.post(reverse("typing-sessions"), body, format="json")

    def test_server_computes_speed_and_accuracy(self):
        res = self.send(words_per_minute=999, accuracy=100)  # client numbers are ignored
        self.assertEqual(res.status_code, 201, res.content)
        data = res.json()
        self.assertEqual(Decimal(data["words_per_minute"]), Decimal("5.0"))  # 25 / 5 per minute
        self.assertEqual(Decimal(data["characters_per_minute"]), Decimal("25.0"))
        self.assertEqual(Decimal(data["accuracy"]), Decimal("83.3"))

    def test_progress_keeps_best_and_completes_at_90(self):
        self.send()  # 83 % accuracy: not completed yet
        p = TypingProgress.objects.get(user=self.user, lesson=self.lesson)
        self.assertEqual((p.attempts, p.completed), (1, False))
        self.send(duration_seconds=30, correct_characters=29, incorrect_characters=1)
        self.send(duration_seconds=120, correct_characters=10, incorrect_characters=10, finished=False)
        p.refresh_from_db()
        self.assertEqual(p.attempts, 3)
        self.assertTrue(p.completed)
        self.assertEqual(p.best_speed, Decimal("11.6"))  # 29/5 in half a minute
        self.assertEqual(p.best_accuracy, Decimal("96.7"))
        lessons = self.client.get(reverse("typing-lessons")).json()
        mine = next(r for r in lessons if r["id"] == self.lesson.pk)
        self.assertTrue(mine["progress"]["completed"])
        self.assertEqual(len(self.client.get(reverse("typing-progress")).json()), 1)

    def test_unfinished_lesson_is_not_completed(self):
        self.send(correct_characters=30, incorrect_characters=0, finished=False)
        self.assertFalse(TypingProgress.objects.get(user=self.user, lesson=self.lesson).completed)

    def test_free_typing_needs_no_lesson(self):
        res = self.send(mode="free", lesson=None)
        self.assertEqual(res.status_code, 201)
        self.assertFalse(TypingProgress.objects.exists())

    def test_rejects_bad_numbers(self):
        self.assertEqual(self.send(lesson=None).status_code, 400)  # lesson mode without a lesson
        self.assertEqual(self.send(correct_characters=40).status_code, 400)  # more correct than typed
        self.assertEqual(self.send(duration_seconds=1, correct_characters=30, incorrect_characters=0).status_code,
                         400)  # 1800 characters per minute
        self.assertEqual(self.send(duration_seconds=0).status_code, 400)
        self.assertFalse(TypingSession.objects.exists())

    def test_sessions_are_private(self):
        self.send()
        res = self.client.get(reverse("typing-sessions"))
        self.assertEqual(res.json()["count"], 1)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse("typing-sessions")).status_code, 401)
        self.assertEqual(self.client.get(reverse("typing-progress")).status_code, 401)
        self.assertEqual(self.send().status_code, 401)


class QueryCountTests(ApiTestCase):
    """Pages must not get slower as lessons and practice history grow (no query per row)."""

    def test_lesson_list_and_stats_use_a_fixed_number_of_queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        self.login()
        for lesson in TypingLesson.objects.exclude(target_text="")[:10]:
            self.client.post(reverse("typing-sessions"), {
                "mode": "lesson", "lesson": lesson.pk, "duration_seconds": 60, "total_characters": 10,
                "correct_characters": 10, "incorrect_characters": 0, "finished": True}, format="json")
        for name in ("typing-lessons", "typing-stats", "typing-progress", "typing-letters"):
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
            self.assertLessEqual(len(ctx), 12, f"{name}: {len(ctx)} queries")
