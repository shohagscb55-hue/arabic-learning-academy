from django.urls import reverse

from core.models import PublishStatus
from core.tests.base import ApiTestCase
from saudi_arabic.models import ArabicExpression
from typing_practice.lookup import letters_only, loose
from vocabulary.models import Vocabulary


class LookupTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        Vocabulary.objects.create(lesson=self.lesson, arabic="مَدْرَسَة", pronunciation_bn="মাদরাসা", meaning_bn="বিদ্যালয়")
        Vocabulary.objects.create(lesson=self.lesson, arabic="أُسْتَاذ", pronunciation_bn="উসতায", meaning_bn="শিক্ষক")
        Vocabulary.objects.create(lesson=self.lesson, arabic="م", pronunciation_bn="মীম", meaning_bn="অক্ষর",
                                  part_of_speech="letter")
        ArabicExpression.objects.create(situation="greetings", arabic="هلا", pronunciation_bn="হালা",
                                        meaning_bn="স্বাগতম", status=PublishStatus.PUBLISHED)
        self.login()

    def find(self, q):
        res = self.client.get(reverse("typing-word-lookup"), {"q": q})
        self.assertEqual(res.status_code, 200)
        return res.json()["match"]

    def test_harakat_are_ignored(self):
        for typed in ("مدرسة", "مَدْرَسَة", "مَدْرَسَةٌ"):
            m = self.find(typed)
            self.assertEqual((m["arabic"], m["pronunciation_bn"], m["meaning_bn"], m["exact"]),
                             ("مَدْرَسَة", "মাদরাসা", "বিদ্যালয়", True), typed)

    def test_loose_match_alif_forms_and_article(self):
        m = self.find("استاذ")
        self.assertEqual((m["meaning_bn"], m["exact"]), ("শিক্ষক", False))
        self.assertEqual(self.find("المدرسة")["meaning_bn"], "বিদ্যালয়")

    def test_saudi_phrase_reports_register(self):
        self.assertEqual(self.find("هلا")["register"], "saudi")

    def test_letters_and_unknown_words(self):
        self.assertIsNone(self.find("م"))  # letter cards are not words
        self.assertIsNone(self.find("سيارة"))
        self.assertEqual(self.client.get(reverse("typing-word-lookup")).status_code, 400)

    def test_unpublished_lessons_hidden(self):
        self.lesson.status = PublishStatus.DRAFT
        self.lesson.save()
        self.assertIsNone(self.find("مدرسة"))

    def test_helpers(self):
        self.assertEqual(letters_only("كِتَابٌ"), "كتاب")
        self.assertEqual(loose("الْكِتَاب"), "كتاب")
        self.assertEqual(loose("إِسْلَام"), "اسلام")
