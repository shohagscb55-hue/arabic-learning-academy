import shutil
import tempfile
import wave
from io import BytesIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from arabic_tts import providers, service
from arabic_tts.engines import tiny_voca
from arabic_tts.models import SpeechRequest, TTSAudio, TTSModelConfig, TTSVoice
from audio.jobs import enqueue, run_jobs
from audio.models import AudioResource, TTSJob
from core.tests.base import ApiTestCase
from saudi_arabic.models import ArabicExpression


def fake_wav(seconds=0.5):
    return tiny_voca.to_wav(__import__("numpy").zeros(int(tiny_voca.SAMPLE_RATE * seconds), dtype="float32"))


class FakeEngine:
    threads = 1
    _session = object()

    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def load(self):
        pass

    def missing_files(self):
        return []

    def synthesize(self, text, speed=1.0, voice=0):
        self.calls.append((text, speed, voice))
        if self.fail:
            raise self.fail
        return tiny_voca.SpeechAudio(wav=fake_wav(), duration_s=0.5, tashkeel="given", diacritized=[text], seconds=0.01)


class TTSBase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media, TTS_AUTO_ENQUEUE=False)
        self.override.enable()
        self.engine = FakeEngine()
        patcher = mock.patch.object(tiny_voca, "_engine", self.engine)
        patcher.start()
        self.addCleanup(patcher.stop)
        providers._instances.clear()
        self.addCleanup(providers._instances.clear)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)
        super().tearDown()

    def generate(self, text="كِتَابٌ", **extra):
        return self.client.post(reverse("tts-generate"), {"text": text, **extra}, format="json")


class SeedTests(TTSBase):
    def test_seeded_models_and_voice_are_honest(self):
        self.assertTrue(TTSModelConfig.objects.get(key="tiny_voca").enabled)
        self.assertFalse(TTSModelConfig.objects.get(key="a3s").enabled)
        self.assertFalse(TTSModelConfig.objects.get(key="silma").enabled)
        self.assertEqual(TTSVoice.objects.count(), 1)  # the model has one voice: no invented male/female pair
        voice = TTSVoice.objects.get()
        self.assertEqual((voice.gender, voice.gender_verified, voice.dialect), ("male", True, "msa"))

    def test_voices_endpoint_hides_unverified_gender(self):
        TTSVoice.objects.create(model=TTSModelConfig.objects.get(key="tiny_voca"), voice_name="x", speaker_id=1,
                                gender="female", gender_verified=False, verified=True)
        res = self.client.get(reverse("tts-voices"))
        self.assertEqual(res.status_code, 200)
        genders = {v["voice_name"]: v["gender"] for v in res.json()}
        self.assertEqual(genders, {"tiny-voca-a000": "male", "x": "unknown"})

    def test_models_endpoint_reports_experimental_as_not_installed(self):
        rows = {m["key"]: m for m in self.client.get(reverse("tts-models")).json()}
        self.assertTrue(rows["tiny_voca"]["status"]["installed"])
        self.assertEqual(rows["tiny_voca"]["dialects"], ["msa"])
        self.assertFalse(rows["a3s"]["status"]["installed"])
        self.assertTrue(rows["silma"]["experimental"])


class GenerateTests(TTSBase):
    def test_login_required(self):
        self.assertEqual(self.generate().status_code, 401)

    def test_queue_then_worker_then_cache_hit(self):
        self.login()
        res = self.generate()
        self.assertEqual(res.status_code, 202)
        job = res.json()
        self.assertEqual((job["status"], job["audio_url"]), ("queued", None))
        self.assertEqual(self.engine.calls, [])  # nothing is synthesised inside the web request

        audio = service.process_next()
        self.assertEqual(audio.status, "done")
        res = self.client.get(reverse("tts-job", args=[job["id"]]))
        self.assertEqual(res.json()["status"], "done")
        url = res.json()["audio_url"]

        self.client.force_authenticate(None)
        file_res = self.client.get(url)
        self.assertEqual(file_res.status_code, 200)
        self.assertEqual(file_res["Content-Type"], "audio/wav")
        with wave.open(BytesIO(b"".join(file_res.streaming_content))) as w:
            self.assertEqual((w.getframerate(), w.getnchannels()), (24000, 1))

        self.login(self.other)
        again = self.generate(text="  كِتَابٌ ")  # same text after normalising → cached
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["id"], job["id"])
        self.assertEqual(len(self.engine.calls), 1)
        self.assertEqual(TTSAudio.objects.get().hits, 1)

    def test_only_new_audio_counts_against_the_limit(self):
        from arabic_tts.views import TTSRateThrottle
        self.login()
        with mock.patch.object(TTSRateThrottle, "THROTTLE_RATES", {"tts": "1/hour"}):
            self.assertEqual(self.generate(text="كِتَابٌ").status_code, 202)
            res = self.generate(text="قَلَمٌ")
            self.assertEqual((res.status_code, res.json()["error"]["code"]), (429, "throttled"))
            service.process_next()
            for _ in range(3):  # already made: replays are free
                self.assertEqual(self.generate(text="كِتَابٌ").status_code, 200)

    def test_typing_words_can_skip_history(self):
        self.login()
        self.generate(text="بَابٌ", save_history=False)
        self.assertEqual(SpeechRequest.objects.count(), 0)
        self.assertEqual(TTSAudio.objects.count(), 1)

    def test_saudi_dialect_is_refused_not_converted(self):
        self.login()
        res = self.generate(text="وش أخبارك؟", dialect="saudi")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "dialect_unsupported")
        self.assertIn("সৌদি", res.json()["error"]["message_bn"])
        self.assertFalse(TTSAudio.objects.exists())

    def test_validation(self):
        self.login()
        self.assertEqual(self.generate(text="hello").json()["error"]["code"], "validation_error")
        with override_settings(TTS_MAX_CHARS=5):
            self.assertEqual(self.generate(text="كتاب جميل").json()["error"]["code"], "text_too_long")
        self.assertEqual(self.generate(speed="3").status_code, 400)
        self.assertEqual(self.generate(voice="nope").json()["error"]["code"], "voice_unavailable")

    def test_disabled_model_stops_generation(self):
        TTSModelConfig.objects.filter(key="tiny_voca").update(enabled=False)
        self.login()
        self.assertEqual(self.generate().json()["error"]["code"], "dialect_unsupported")

    def test_jobs_and_history_are_private(self):
        self.login()
        job_id = self.generate().json()["id"]
        self.login(self.other)
        self.assertEqual(self.client.get(reverse("tts-job", args=[job_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("tts-history")).json()["count"], 0)
        self.login(self.staff)
        self.assertEqual(self.client.get(reverse("tts-job", args=[job_id])).status_code, 200)
        self.login()
        self.assertEqual(self.client.get(reverse("tts-history")).json()["count"], 1)

    def test_bad_or_tampered_audio_link(self):
        self.assertEqual(self.client.get(reverse("tts-audio", args=["abc"])).status_code, 404)

    def test_failure_is_retried_then_marked_failed(self):
        self.engine.fail = RuntimeError("boom")
        self.login()
        self.generate()
        self.assertEqual(service.process_next().status, "queued")
        self.assertEqual(service.process_next().status, "failed")
        self.assertIsNone(service.process_next())

    def test_health_and_cleanup(self):
        res = self.client.get(reverse("tts-health")).json()
        self.assertFalse(res["worker_running"])
        service.heartbeat()
        self.assertTrue(self.client.get(reverse("tts-health")).json()["ready"])
        self.login()
        self.generate()
        service.process_next()
        TTSAudio.objects.update(last_used_at="2020-01-01T00:00:00Z")
        self.assertEqual(service.cleanup(30), 1)
        self.assertFalse(SpeechRequest.objects.exists())

    def test_worker_command_once(self):
        self.login()
        self.generate()
        call_command("tts_worker", "--once", "--no-lessons", stdout=BytesIOText())
        self.assertEqual(TTSAudio.objects.get().status, "done")


class BytesIOText:
    def write(self, s):
        pass

    def flush(self):
        pass


@override_settings(TTS_PROVIDER="tiny_voca")
class LessonAudioTests(TTSBase):
    def test_words_get_free_audio_and_saudi_phrases_are_skipped(self):
        from audio.tts import TinyVocaProvider
        saudi = ArabicExpression.objects.create(arabic="وش أخبارك؟", meaning_bn="কেমন আছ?", register="saudi")
        self.assertTrue(enqueue("vocabulary", self.word))
        self.assertFalse(enqueue("expression", saudi))  # never read Saudi text with MSA rules
        counts = run_jobs(provider=TinyVocaProvider())
        self.assertEqual(counts["done"], 1)
        audio = AudioResource.objects.get()
        self.assertEqual((audio.provider, audio.voice_id), ("tiny_voca", "tiny-voca-a000"))
        self.assertTrue(audio.file.name.endswith(".wav"))
        self.assertTrue(audio.commercial_use_allowed)
        self.assertEqual(TTSJob.objects.get().status, "done")

    def test_provider_only_runs_its_own_jobs(self):
        from audio.tts import TinyVocaProvider
        enqueue("vocabulary", self.word, provider_name="other")
        self.assertEqual(run_jobs(provider=TinyVocaProvider())["done"], 0)
        self.assertEqual(self.engine.calls, [])


class FrontEndTests(SimpleTestCase):
    def test_vowelled_detection_and_chunks(self):
        self.assertTrue(tiny_voca.is_vowelled("كِتَابٌ"))
        self.assertFalse(tiny_voca.is_vowelled("ذهب الطالب"))
        long = "كلمة " * 120
        parts = tiny_voca.chunks("جملة أولى. جملة ثانية؟ " + long)
        self.assertEqual(parts[:2], ["جملة أولى.", "جملة ثانية؟"])
        self.assertTrue(all(len(p) <= tiny_voca.MAX_CHUNK_CHARS for p in parts))

    def test_cache_key_changes_with_settings(self):
        voice = TTSVoice(voice_name="v")
        from decimal import Decimal
        a = service.make_cache_key("كتاب", "msa", voice, "m1", Decimal("1"), "wav")
        self.assertEqual(a, service.make_cache_key(" كتاب  ", "msa", voice, "m1", Decimal("1.00"), "wav"))
        self.assertNotEqual(a, service.make_cache_key("كتاب", "msa", voice, "m2", Decimal("1"), "wav"))
        self.assertNotEqual(a, service.make_cache_key("كتاب", "msa", voice, "m1", Decimal("0.9"), "wav"))


MODEL_DIR = Path(settings.TTS_MODEL_DIR)


class RealModelTests(SimpleTestCase):
    """Runs only where the model files are downloaded (`manage.py tts_download_models`)."""

    def setUp(self):
        self.engine = tiny_voca.TinyVocaEngine(MODEL_DIR)
        if self.engine.missing_files():
            self.skipTest("TTS model files not downloaded")

    def test_real_speech(self):
        self.assertEqual(self.engine.verify(), [])
        out = self.engine.synthesize("مَا اسْمُكَ؟")
        self.assertEqual(out.tashkeel, "given")
        self.assertIn("اسْمُكَ", out.diacritized[0])  # the lesson's own vowels are kept (CATT would drop the u)
        self.assertGreater(out.duration_s, 0.3)
        with wave.open(BytesIO(out.wav)) as w:
            self.assertEqual((w.getframerate(), w.getsampwidth()), (24000, 2))
        unvowelled = self.engine.synthesize("ذهب الطالب إلى المسجد. عندي 3 كتب.")
        self.assertEqual(unvowelled.tashkeel, "catt")
        self.assertGreater(unvowelled.duration_s, 1.0)
