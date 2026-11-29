import io
import shutil
import tempfile
import urllib.error
from unittest import mock

from django.core.management import call_command
from django.test import override_settings

from audio.models import AudioResource
from audio.services import pending_items, spoken_text
from audio.tts import ElevenLabsProvider, TTSError
from core.tests.base import ApiTestCase
from saudi_arabic.models import ArabicExpression
from vocabulary.models import Vocabulary


def fake_response(audio=b"ID3fake-mp3", cost="7"):
    resp = mock.MagicMock()
    resp.read.return_value = audio
    resp.headers = {"character-cost": cost}
    cm = mock.MagicMock()
    cm.__enter__.return_value = resp
    return cm


@override_settings(ELEVENLABS_API_KEY="test-key", ELEVENLABS_PLAN="free", ELEVENLABS_VOICE_ID="voice1",
                   ELEVENLABS_MODEL_ID="eleven_multilingual_v2")
class TTSTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()
        ArabicExpression.objects.create(situation="greetings", arabic="هلا", pronunciation_bn="হালা",
                                        meaning_bn="হ্যালো", saudi_equivalent="هلا")

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def test_request_shape_and_free_plan_licence(self):
        with mock.patch("audio.tts.urllib.request.urlopen", return_value=fake_response()) as op:
            r = ElevenLabsProvider().synthesize("كِتَاب")
        req = op.call_args.args[0]
        self.assertIn("/v1/text-to-speech/voice1", req.full_url)
        self.assertEqual(req.get_header("Xi-api-key"), "test-key")
        self.assertIn('"model_id": "eleven_multilingual_v2"', req.data.decode())
        self.assertEqual(r.characters, 7)
        self.assertFalse(r.commercial_use_allowed)
        self.assertIn("non-commercial", r.license_note)
        self.assertIn("elevenlabs.io", r.attribution)

    @override_settings(ELEVENLABS_PLAN="starter")
    def test_paid_plan_marks_commercial(self):
        with mock.patch("audio.tts.urllib.request.urlopen", return_value=fake_response()):
            r = ElevenLabsProvider().synthesize("كتاب")
        self.assertTrue(r.commercial_use_allowed)
        self.assertEqual(r.attribution, "")

    @override_settings(ELEVENLABS_API_KEY="")
    def test_missing_key(self):
        with self.assertRaises(TTSError):
            ElevenLabsProvider()

    def test_http_error_is_reported(self):
        err = urllib.error.HTTPError("u", 401, "unauthorized", {}, io.BytesIO(b'{"detail":"bad key"}'))
        with mock.patch("audio.tts.urllib.request.urlopen", side_effect=err):
            with self.assertRaises(TTSError) as ctx:
                ElevenLabsProvider().synthesize("كتاب")
        self.assertEqual(ctx.exception.status, 401)

    def test_letters_speak_their_name(self):
        letter = Vocabulary.objects.create(arabic="ب", pronunciation_bn="বা", meaning_bn="অক্ষর বা",
                                           meaning_en="بَاء", part_of_speech="letter")
        self.assertEqual(spoken_text(letter), "بَاء")
        self.assertEqual(spoken_text(self.word), "كِتَاب")

    def test_command_dry_run_spends_nothing(self):
        out = io.StringIO()
        with mock.patch("audio.tts.urllib.request.urlopen") as op:
            call_command("generate_audio", "--dry-run", stdout=out)
        op.assert_not_called()
        self.assertIn("FREE (non-commercial", out.getvalue())
        self.assertEqual(AudioResource.objects.count(), 0)

    def test_command_generates_once_respects_budget_and_is_served(self):
        with mock.patch("audio.tts.urllib.request.urlopen", side_effect=lambda *a, **k: fake_response()) as op:
            call_command("generate_audio", "--budget", "5", stdout=io.StringIO())   # "كِتَاب" = 6 chars > 5
            self.assertEqual(op.call_count, 0)
            call_command("generate_audio", stdout=io.StringIO())
            self.assertEqual(op.call_count, 2)                                      # word + expression
            call_command("generate_audio", stdout=io.StringIO())
            self.assertEqual(op.call_count, 2)                                      # nothing pending: no new spend
        a = AudioResource.objects.get(vocabulary=self.word)
        self.assertEqual((a.source, a.provider, a.text, a.characters), ("tts", "elevenlabs", "كِتَاب", 7))
        self.assertFalse(a.commercial_use_allowed)
        self.assertTrue(a.file.name.endswith(".mp3"))
        self.assertEqual(pending_items({"vocabulary", "expression"}, ElevenLabsProvider()), [])
        self.login()
        v = self.client.get(f"/api/curriculum/vocabulary/?lesson={self.lesson.id}").data["results"][0]
        self.assertTrue(v["audio"][0]["file"].startswith("/media/audio/"))
        self.assertIn("elevenlabs.io", v["audio"][0]["attribution"])

    def test_example_audio_is_separate_and_dashes_are_cleaned(self):
        ArabicExpression.objects.filter(arabic="هلا").update(example_arabic="— خَلَّصْت؟ — تَم")
        with mock.patch("audio.tts.urllib.request.urlopen", side_effect=lambda *a, **k: fake_response()) as op:
            call_command("generate_audio", "--kinds", "expression_example", stdout=io.StringIO())
            sent = op.call_args.args[0].data.decode("unicode_escape")
        self.assertEqual(op.call_count, 1)                    # only the expression that has an example
        self.assertNotIn("—", sent)
        a = AudioResource.objects.get()
        self.assertEqual((a.purpose, a.text), ("example", "خَلَّصْت؟، تَم"))
        # main audio is still pending: purposes are tracked separately
        kinds = {i.kind for i in pending_items({"expression", "expression_example"}, ElevenLabsProvider())}
        self.assertEqual(kinds, {"expression"})

    def test_unknown_kind_rejected(self):
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command("generate_audio", "--kinds", "letters", stdout=io.StringIO())

    def test_command_stops_when_voice_needs_paid_plan(self):
        body = b'{"detail":{"status":"free_users_not_allowed","message":"You need to be on the creator tier"}}'
        err = urllib.error.HTTPError("u", 400, "bad request", {}, io.BytesIO(body))
        with mock.patch("audio.tts.urllib.request.urlopen", side_effect=err) as op:
            call_command("generate_audio", stdout=io.StringIO(), stderr=io.StringIO())
        self.assertEqual(op.call_count, 1)

    def test_command_stops_after_three_consecutive_failures(self):
        Vocabulary.objects.bulk_create([Vocabulary(lesson=self.lesson, arabic=w, pronunciation_bn="x", meaning_bn="y")
                                        for w in ["بيت", "باب", "قلم"]])
        with mock.patch("audio.tts.urllib.request.urlopen", side_effect=TimeoutError("slow")) as op:
            call_command("generate_audio", stdout=io.StringIO(), stderr=io.StringIO())
        self.assertEqual(op.call_count, 3)

    def test_command_stops_on_auth_error(self):
        err = urllib.error.HTTPError("u", 401, "unauthorized", {}, io.BytesIO(b"no"))
        errout = io.StringIO()
        with mock.patch("audio.tts.urllib.request.urlopen", side_effect=err) as op:
            call_command("generate_audio", stdout=io.StringIO(), stderr=errout)
        self.assertEqual(op.call_count, 1)
        self.assertIn("Stopping", errout.getvalue())
        self.assertEqual(AudioResource.objects.count(), 0)
