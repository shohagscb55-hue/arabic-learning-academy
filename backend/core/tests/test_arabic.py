from django.test import SimpleTestCase

from core.arabic import contains_arabic, normalize_any, normalize_arabic, similarity


class ArabicNormalisationTests(SimpleTestCase):
    def test_strips_harakat(self):
        self.assertEqual(normalize_arabic("كِتَابٌ"), "كتاب")

    def test_unifies_hamza_seats_and_ta_marbuta(self):
        self.assertEqual(normalize_arabic("أَنَا"), normalize_arabic("انا"))
        self.assertEqual(normalize_arabic("مَدْرَسَة"), normalize_arabic("مدرسه"))
        self.assertEqual(normalize_arabic("إلى"), normalize_arabic("الي"))

    def test_removes_tatweel_punctuation_and_spaces(self):
        self.assertEqual(normalize_arabic("  مـــرحبا ،  كيفك؟ "), "مرحبا كيفك")

    def test_different_words_stay_different(self):
        self.assertNotEqual(normalize_arabic("قلب"), normalize_arabic("كلب"))

    def test_bengali_normalisation(self):
        self.assertEqual(normalize_any("  আমার নাম। "), "আমার নাম")
        self.assertFalse(contains_arabic("আমার"))

    def test_similarity(self):
        self.assertEqual(similarity("كتاب", "كِتَابٌ"), 1.0)
        self.assertGreater(similarity("مدرسة", "مدرسا"), 0.7)
        self.assertLess(similarity("بيت", "سيارة"), 0.5)
