import io
import shutil
import tempfile
from unittest import mock

from django.core.management import call_command
from django.test import override_settings

from audio.models import AudioResource
from audio.services import pending_items, spoken_text
from arabic_tts.engines import tiny_voca
from arabic_tts.engines.tiny_voca import EngineError, SpeechAudio
from audio.tts import PROVIDERS, TTSError, TinyVocaProvider, get_tts_provider
from core.tests.base import ApiTestCase
from saudi_arabic.models import ArabicExpression
from vocabulary.models import Vocabulary


class FakeEngine:
    """Stands in for the Tiny-Voca model (no model files needed)."""

    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def synthesize(self, text, speed=1.0, voice=0):
        self.calls.append(text)
        if self.fail:
            raise self.fail
        return SpeechAudio(wav=b"RIFF" + text.encode(), duration_s=0.5, tashkeel="given")


@override_settings(TTS_PROVIDER="tiny_voca")
class TTSTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()
        self.engine = FakeEngine()
        patcher = mock.patch.object(tiny_voca, "_engine", self.engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        ArabicExpression.objects.create(situation="greetings", arabic="مَرْحَبًا", pronunciation_bn="মারহাবান",
                                        meaning_bn="হ্যালো", register="both")
        ArabicExpression.objects.create(situation="greetings", arabic="هلا", pronunciation_bn="হালা",
                                        meaning_bn="হ্যালো", saudi_equivalent="هلا", register="saudi")

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def test_free_provider_result(self):
        r = TinyVocaProvider().synthesize("كِتَاب")
        self.assertEqual((r.provider, r.extension, r.characters, r.attribution), ("tiny_voca", "wav", 6, ""))
        self.assertTrue(r.commercial_use_allowed)
        self.assertIn("Apache-2.0", r.license_note)
        with self.assertRaises(TTSError):
            TinyVocaProvider().synthesize("  ")

    def test_only_free_providers_exist(self):
        self.assertEqual(set(PROVIDERS), {"tiny_voca"})
        with self.assertRaises(TTSError):
            get_tts_provider("elevenlabs")

    def test_letters_speak_their_name(self):
        letter = Vocabulary.objects.create(arabic="ب", pronunciation_bn="বা", meaning_bn="অক্ষর বা",
                                           meaning_en="بَاء", part_of_speech="letter")
        self.assertEqual(spoken_text(letter), "بَاء")
        self.assertEqual(spoken_text(self.word), "كِتَاب")
        syllable = Vocabulary.objects.create(arabic="بَ", pronunciation_bn="বা", meaning_bn="বা", meaning_en="ba",
                                             part_of_speech="letter")
        self.assertEqual(spoken_text(syllable), "بَ")

    def test_command_dry_run_spends_nothing(self):
        out = io.StringIO()
        call_command("generate_audio", "--dry-run", stdout=out)
        self.assertEqual(self.engine.calls, [])
        self.assertIn("free, self-hosted", out.getvalue())
        self.assertEqual(AudioResource.objects.count(), 0)

    def test_command_generates_once_respects_budget_and_is_served(self):
        call_command("generate_audio", "--budget", "5", stdout=io.StringIO())   # "كِتَاب" = 6 chars > 5
        self.assertEqual(len(self.engine.calls), 0)
        call_command("generate_audio", stdout=io.StringIO())
        self.assertEqual(self.engine.calls, ["كِتَاب", "مَرْحَبًا"])          # the Saudi phrase is skipped
        call_command("generate_audio", stdout=io.StringIO())
        self.assertEqual(len(self.engine.calls), 2)                               # nothing pending: no new work
        a = AudioResource.objects.get(vocabulary=self.word)
        self.assertEqual((a.source, a.provider, a.text, a.characters), ("tts", "tiny_voca", "كِتَاب", 6))
        self.assertTrue(a.commercial_use_allowed)
        self.assertTrue(a.file.name.endswith(".wav"))
        self.assertEqual(pending_items({"vocabulary", "expression"}, TinyVocaProvider()), [])
        self.login()
        v = self.client.get(f"/api/v1/vocabulary/?lesson={self.lesson.id}").data["results"][0]
        self.assertTrue(v["audio"][0]["file"].startswith("/media/audio/"))
        self.assertEqual(v["audio"][0]["attribution"], "")

    def test_example_audio_is_separate_and_dashes_are_cleaned(self):
        ArabicExpression.objects.filter(arabic="مَرْحَبًا").update(example_arabic="— خَلَّصْت؟ — تَم")
        call_command("generate_audio", "--kinds", "expression_example", stdout=io.StringIO())
        self.assertEqual(len(self.engine.calls), 1)          # only the expression that has an example
        self.assertNotIn("—", self.engine.calls[0])
        a = AudioResource.objects.get()
        self.assertEqual((a.purpose, a.text), ("example", "خَلَّصْت؟، تَم"))
        # main audio is still pending: purposes are tracked separately
        kinds = {i.kind for i in pending_items({"expression", "expression_example"}, TinyVocaProvider())}
        self.assertEqual(kinds, {"expression"})

    def test_unknown_kind_rejected(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command("generate_audio", "--kinds", "letters", stdout=io.StringIO())

    def test_command_stops_after_three_consecutive_failures(self):
        Vocabulary.objects.bulk_create([Vocabulary(lesson=self.lesson, arabic=w, pronunciation_bn="x", meaning_bn="y")
                                        for w in ["بيت", "باب", "قلم"]])
        self.engine.fail = EngineError("model broken")
        errout = io.StringIO()
        call_command("generate_audio", stdout=io.StringIO(), stderr=errout)
        self.assertEqual(len(self.engine.calls), 3)
        self.assertIn("Stopping", errout.getvalue())
        self.assertEqual(AudioResource.objects.count(), 0)
