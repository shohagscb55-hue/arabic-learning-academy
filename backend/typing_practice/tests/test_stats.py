from decimal import Decimal

from django.urls import reverse

from core.tests.base import ApiTestCase
from typing_practice.models import TypingLesson, TypingSession


class TimedTestAndStatsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def run_test(self, minutes=1, seconds=60, correct=100, wrong=0, **kw):
        body = {"mode": "test", "test_minutes": minutes, "duration_seconds": seconds, "total_characters": correct + wrong,
                "correct_characters": correct, "incorrect_characters": wrong, "finished": True, **kw}
        return self.client.post(reverse("typing-sessions"), body, format="json")

    def test_timed_test_rules(self):
        self.assertEqual(self.run_test(minutes=None).status_code, 400)  # length is required
        self.assertEqual(self.run_test(minutes=1, seconds=200).status_code, 400)  # longer than the test
        res = self.run_test(lesson=TypingLesson.objects.first().pk)  # a test is never a lesson attempt
        self.assertEqual(res.status_code, 201)
        self.assertIsNone(res.json()["lesson"])
        self.assertEqual(self.run_test(minutes=11).status_code, 400)

    def test_stats(self):
        empty = self.client.get(reverse("typing-stats")).json()
        self.assertEqual((empty["tests_taken"], empty["best_test_wpm"], empty["recent_tests"]), (0, None, []))
        self.assertEqual(empty["lessons_total"], 37)  # the free-typing lesson has no target text
        self.run_test(correct=100, wrong=0)  # 20 wpm, 100 %
        self.run_test(minutes=2, seconds=120, correct=300, wrong=20)  # 30 wpm, 93.8 %
        lesson = TypingLesson.objects.get(level=3, order=1)
        self.client.post(reverse("typing-sessions"), {
            "mode": "lesson", "lesson": lesson.pk, "duration_seconds": 30, "total_characters": 8,
            "correct_characters": 8, "incorrect_characters": 0, "finished": True}, format="json")
        stats = self.client.get(reverse("typing-stats")).json()
        self.assertEqual(stats["tests_taken"], 2)
        self.assertEqual(Decimal(stats["best_test_wpm"]), Decimal("30.0"))
        self.assertEqual(Decimal(stats["best_test_accuracy"]), Decimal("100.0"))
        self.assertEqual(Decimal(stats["recent_test_wpm"]), Decimal("25.0"))
        self.assertEqual(stats["sessions"], 3)
        self.assertEqual(stats["practice_minutes"], 4)  # 60 + 120 + 30 seconds
        self.assertEqual(stats["lessons_completed"], 1)
        self.assertEqual([t["test_minutes"] for t in stats["recent_tests"]], [2, 1])
        self.assertEqual(len(stats["daily"]), 14)
        today = stats["daily"][-1]
        self.assertEqual((today["minutes"], today["sessions"], Decimal(today["best_wpm"])), (4, 3, Decimal("30.0")))
        self.assertEqual(stats["daily"][0]["sessions"], 0)
        self.assertIsNone(stats["daily"][0]["best_wpm"])
        levels = {row["level"]: row for row in stats["levels"]}
        self.assertEqual(sorted(levels), list(range(1, 8)))  # level 8 (free typing) has nothing to complete
        self.assertEqual((levels[3]["completed"], levels[3]["total"]), (1, 4))
        self.assertEqual(sum(r["total"] for r in stats["levels"]), 37)

    def test_old_sessions_fall_out_of_the_chart(self):
        from datetime import timedelta

        from django.utils import timezone
        self.run_test()
        TypingSession.objects.update(completed_at=timezone.now() - timedelta(days=20))
        stats = self.client.get(reverse("typing-stats")).json()
        self.assertEqual(sum(d["sessions"] for d in stats["daily"]), 0)
        self.assertEqual(stats["tests_taken"], 1)

    def test_stats_are_private(self):
        self.run_test()
        other = type(self.user).objects.create_user("other", "other@example.com", "Str0ng-pass-123")
        self.login(other)
        self.assertEqual(self.client.get(reverse("typing-stats")).json()["tests_taken"], 0)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse("typing-stats")).status_code, 401)
        self.assertEqual(TypingSession.objects.count(), 1)


class DailyGoalTests(ApiTestCase):
    def test_typing_time_counts_as_writing_in_todays_goal(self):
        from progress.services import get_today_goal
        self.login()
        res = self.client.post(reverse("typing-sessions"), {
            "mode": "test", "test_minutes": 2, "duration_seconds": 120, "total_characters": 100,
            "correct_characters": 100, "incorrect_characters": 0, "finished": True}, format="json")
        self.assertEqual(res.status_code, 201)
        goal = get_today_goal(self.user)
        self.assertEqual(goal.targets["writing"], 5)
        self.assertEqual(goal.minutes_done["writing"], 2)
        self.assertEqual(goal.total_target, 50)
        self.assertEqual(goal.percent, 4)  # 2 of 50 minutes
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
