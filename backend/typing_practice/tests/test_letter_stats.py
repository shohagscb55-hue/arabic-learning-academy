from decimal import Decimal

from django.urls import reverse

from core.tests.base import ApiTestCase
from typing_practice.models import TypingLesson, TypingLetterStat


class LetterStatTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.login()
        self.lesson = TypingLesson.objects.get(level=4, order=1)

    def send(self, letters, mode="lesson"):
        body = {"mode": mode, "duration_seconds": 60, "total_characters": 20, "correct_characters": 20,
                "incorrect_characters": 3, "finished": True, "letters": letters}
        if mode == "lesson":
            body["lesson"] = self.lesson.pk
        if mode == "test":
            body["test_minutes"] = 1
        return self.client.post(reverse("typing-sessions"), body, format="json")

    def test_tallies_add_up_and_hardest_letters_are_listed(self):
        self.assertEqual(self.send({"ق": {"attempts": 4, "mistakes": 2, "typed_instead": {"ك": 2}},
                                    "ب": {"attempts": 10, "mistakes": 0}}).status_code, 201)
        self.assertEqual(self.client.get(reverse("typing-stats")).json()["difficult_letters"], [])  # < 5 attempts
        self.send({"ق": {"attempts": 2, "mistakes": 1, "typed_instead": {"ف": 1}},
                   "ح": {"attempts": 8, "mistakes": 2, "typed_instead": {"ه": 2}}}, mode="test")
        stat = TypingLetterStat.objects.get(user=self.user, character="ق")
        self.assertEqual((stat.attempts, stat.mistakes, stat.typed_instead), (6, 3, {"ك": 2, "ف": 1}))
        hard = self.client.get(reverse("typing-stats")).json()["difficult_letters"]
        self.assertEqual([h["character"] for h in hard], ["ق", "ح"])  # 50 % before 25 %
        self.assertEqual(Decimal(hard[0]["error_rate"]), Decimal("50.0"))
        self.assertEqual(hard[0]["typed_instead"], ["ك", "ف"])
        self.assertEqual(hard[0]["name_bn"], "ক্বাফ")

    def test_rejects_bad_tallies(self):
        self.assertEqual(self.send({"x": {"attempts": 1, "mistakes": 0}}).status_code, 400)  # not an Arabic letter
        self.assertEqual(self.send({"َ": {"attempts": 1, "mistakes": 0}}).status_code, 400)  # a diacritic
        self.assertEqual(self.send({"ق": {"attempts": 1, "mistakes": 2}}).status_code, 400)
        self.assertFalse(TypingLetterStat.objects.exists())

    def test_free_typing_tallies_are_ignored_and_stats_are_private(self):
        self.send({"ق": {"attempts": 9, "mistakes": 9}}, mode="free")
        self.assertFalse(TypingLetterStat.objects.exists())
        self.send({"ق": {"attempts": 9, "mistakes": 9}})
        other = type(self.user).objects.create_user("other", "other@example.com", "Str0ng-pass-123")
        self.login(other)
        self.assertEqual(self.client.get(reverse("typing-stats")).json()["difficult_letters"], [])
