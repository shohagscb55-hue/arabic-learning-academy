import io
import shutil
import tempfile
import unicodedata
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from arabic_tts.engines import tiny_voca
from typing_practice.models import ArabicLetter

ALPHABET = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"


class FakeEngine:
    def __init__(self):
        self.calls = []

    def load(self):
        pass

    def synthesize(self, text, speed=1.0, voice=0, tashkeel="auto"):
        self.calls.append((text, tashkeel))
        return tiny_voca.SpeechAudio(wav=b"RIFF....WAVE", duration_s=0.5, tashkeel=tashkeel)


class LetterDataTests(TestCase):
    def test_all_28_letters_in_alphabet_order(self):
        letters = ArabicLetter.objects.filter(kind="letter")
        self.assertEqual("".join(l.character for l in letters), ALPHABET)

    def test_hamza_forms_and_special_letters(self):
        forms = set(ArabicLetter.objects.filter(kind="form").values_list("character", flat=True))
        self.assertEqual(forms, {"ء", "أ", "إ", "آ", "ؤ", "ئ", "ة", "ى", "لا"})

    def test_diacritics_are_combining_marks_not_letters(self):
        marks = ArabicLetter.objects.filter(kind="diacritic")
        self.assertEqual(marks.count(), 9)
        for m in marks:
            self.assertTrue(unicodedata.combining(m.character), m.letter_name_ar)
            self.assertEqual(m.syllables_text, "")

    def test_names_are_vowelled_and_bengali_filled(self):
        for l in ArabicLetter.objects.exclude(kind="diacritic"):
            self.assertTrue(any(unicodedata.combining(c) for c in l.letter_name_ar), l.character)  # has tashkeel
            self.assertTrue(l.bengali_pronunciation and l.example_ar and l.example_meaning_bn, l.character)
            self.assertIn(l.character.replace("لا", "ل"), l.example_ar.replace("لَا", "لا"), l.character)

    def test_similar_letters_have_distinct_bengali_names(self):
        name = {l.character: l.bengali_pronunciation for l in ArabicLetter.objects.all()}
        self.assertNotEqual(name["ح"], name["ه"])
        self.assertNotEqual(name["ق"], name["ك"])
        self.assertEqual((name["ط"], name["ز"]), ("ত্বোয়া", "যায়"))

    def test_difficult_sounds_explained(self):
        hard = set(ArabicLetter.objects.filter(is_difficult=True).values_list("character", flat=True))
        self.assertEqual(hard, set("عحخغقصضطظ"))
        self.assertFalse(ArabicLetter.objects.filter(is_difficult=True, sound_note_bn="").exists())

    def test_syllables(self):
        self.assertEqual(ArabicLetter.objects.get(character="م").syllables_text, "مَ، مِ، مُ")
        self.assertEqual(ArabicLetter.objects.get(character="ا").syllables_text, "")
        self.assertEqual(ArabicLetter.objects.get(character="أ").syllables_text, "")


class LetterApiAndAudioTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()
        self.addCleanup(shutil.rmtree, self.media, True)
        self.addCleanup(self.override.disable)

    def test_public_list(self):
        res = self.client.get(reverse("typing-letters"))
        self.assertEqual(res.status_code, 200)
        rows = res.json()
        self.assertEqual(len(rows), 46)
        mim = next(r for r in rows if r["character"] == "م")
        self.assertEqual((mim["letter_name_ar"], mim["bengali_pronunciation"]), ("مِيم", "মীম"))
        self.assertIsNone(mim["audio_url"])

    def test_generate_audio_uses_own_tashkeel_and_skips_diacritics(self):
        engine = FakeEngine()
        with mock.patch.object(tiny_voca, "_engine", engine):
            call_command("typing_generate_audio", stdout=io.StringIO())
            first = len(engine.calls)
            call_command("typing_generate_audio", stdout=io.StringIO())  # nothing new
        # 37 names + 37 examples + 27 syllable sets (28 letters minus alif) + 27 lessons of levels 3-7
        self.assertEqual(first, 128)
        self.assertEqual(len(engine.calls), 128)
        self.assertTrue(all(mode == "given" for _, mode in engine.calls))
        texts = [t for t, _ in engine.calls]
        self.assertNotIn("فَتْحَة", texts)
        self.assertIn("مِنْ، فِي، لَا", texts)  # word lists are read with pauses
        self.assertIn("شُكْرًا", texts)
        self.assertNotIn("ا ب ت ث ج ح خ", texts)  # letter lessons use the letters' own audio
        lessons = self.client.get(reverse("typing-lessons")).json()
        self.assertTrue(all(bool(r["audio_url"]) == (3 <= r["level"] <= 7) for r in lessons))
        # Editing a lesson's text removes its old audio; the next run makes it again.
        from typing_practice.models import TypingLesson
        lesson = TypingLesson.objects.get(level=6, order=3)
        lesson.title_bn = "ধন্যবাদ!"
        lesson.save()
        self.assertTrue(TypingLesson.objects.get(pk=lesson.pk).audio_file)  # title only: audio kept
        lesson.target_text = "شُكْرًا جَزِيلًا"
        lesson.save()
        self.assertFalse(TypingLesson.objects.get(pk=lesson.pk).audio_file)
        with mock.patch.object(tiny_voca, "_engine", engine):
            call_command("typing_generate_audio", stdout=io.StringIO())
        self.assertEqual(engine.calls[-1][0], "شُكْرًا جَزِيلًا")
        self.assertTrue(TypingLesson.objects.get(pk=lesson.pk).audio_file)
        mim = self.client.get(reverse("typing-letters")).json()
        mim = next(r for r in mim if r["character"] == "م")
        self.assertTrue(mim["audio_url"].startswith("/media/audio/letters/"))
        self.assertTrue(mim["syllables_audio_url"] and mim["example_audio_url"])
