from datetime import timedelta
from unittest import mock

from core.tests.base import ApiTestCase
from progress.models import LearningStreak, today
from vocabulary.models import SavedWord


class StreakTests(ApiTestCase):
    def test_streak_counts_consecutive_days_and_resets(self):
        s = LearningStreak.objects.create(user=self.user)
        d = today()
        s.record(d - timedelta(days=2))
        s.record(d - timedelta(days=1))
        s.record(d - timedelta(days=1))  # same day twice doesn't double count
        self.assertEqual((s.current, s.longest), (2, 2))
        s.record(d + timedelta(days=2))  # gap
        self.assertEqual((s.current, s.longest), (1, 2))


class ProgressApiTests(ApiTestCase):
    def test_dashboard_shape(self):
        self.login()
        r = self.client.get("/api/v1/progress/dashboard/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["today"]["targets"],
                         {"vocabulary": 10, "grammar": 10, "listening": 10, "speaking": 10, "revision": 5,
                          "writing": 5})
        self.assertEqual(r.data["next_lesson"]["id"], self.lesson.id)
        self.assertEqual(len(r.data["week"]), 7)

    def test_activity_logging_caps_and_validates(self):
        self.login()
        r = self.client.post("/api/v1/progress/activity/", {"category": "listening", "minutes": 10}, format="json")
        self.assertEqual(r.data["minutes_done"]["listening"], 10)
        self.assertEqual(r.data["percent"], round(100 * 10 / 50))
        self.assertEqual(self.client.post("/api/v1/progress/activity/", {"category": "dancing", "minutes": 5},
                                          format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/v1/progress/activity/", {"category": "speaking", "minutes": 999},
                                          format="json").status_code, 400)

    def test_saved_word_spaced_repetition(self):
        self.login()
        r = self.client.post("/api/v1/vocabulary/saved/", {"vocabulary": self.word.id}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.post("/api/v1/vocabulary/saved/", {"vocabulary": self.word.id},
                                          format="json").status_code, 400)
        wid = r.data["id"]
        self.assertEqual(len(self.client.get("/api/v1/vocabulary/saved/due/").data), 1)
        r = self.client.post(f"/api/v1/vocabulary/saved/{wid}/review/", {"correct": True}, format="json")
        self.assertEqual(r.data["box"], 2)
        self.assertEqual(r.data["due_date"], str(today() + timedelta(days=2)))
        r = self.client.post(f"/api/v1/vocabulary/saved/{wid}/review/", {"correct": False}, format="json")
        self.assertEqual(r.data["box"], 1)
        self.assertEqual(self.client.get("/api/v1/vocabulary/saved/due/").data, [])
        # vocabulary list reflects saved state
        v = self.client.get(f"/api/v1/vocabulary/?lesson={self.lesson.id}").data["results"][0]
        self.assertTrue(v["is_saved"])

    def test_saved_words_and_notes_are_private(self):
        SavedWord.objects.create(user=self.other, vocabulary=self.word)
        self.login()
        self.assertEqual(self.client.get("/api/v1/vocabulary/saved/").data["count"], 0)
        note = self.client.post("/api/v1/progress/notes/", {"title": "নোট", "body": "আমার নোট", "lesson": self.lesson.id},
                                format="json")
        self.assertEqual(note.status_code, 201)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/v1/progress/notes/{note.data['id']}/").status_code, 404)

    def test_mark_lesson_complete_blocked_when_exercises_exist(self):
        self.login()
        r = self.client.post("/api/v1/progress/lessons/mark/", {"lesson": self.lesson.id, "status": "completed"},
                             format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/v1/progress/lessons/mark/", {"lesson": self.lesson.id, "status": "in_progress"},
                             format="json")
        self.assertEqual(r.data["status"], "in_progress")

    def test_monthly_report(self):
        self.login()
        self.client.post("/api/v1/progress/activity/", {"category": "speaking", "minutes": 12}, format="json")
        r = self.client.get("/api/v1/progress/reports/monthly/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["minutes_by_category"]["speaking"], 12)
        self.assertEqual(r.data["active_days"], 1)
        self.assertEqual(self.client.get("/api/v1/progress/reports/monthly/?month=13").status_code, 400)
