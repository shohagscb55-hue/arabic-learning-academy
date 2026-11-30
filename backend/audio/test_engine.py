"""Milestone 8: audio engine — storage backends, TTS job queue, server speech-to-text with fallbacks."""
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.files.base import ContentFile
from django.core.files.storage import InMemoryStorage, storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from audio import jobs, stt
from audio.models import AudioResource, TTSJob
from audio.tts import SynthesisResult, TTSError
from core.tests.base import ApiTestCase
from vocabulary.models import Vocabulary

VOICE = "voice1"


class FakeTTS:
    name = "elevenlabs"
    voice_id = VOICE

    def __init__(self, errors=()):
        self.errors = list(errors)
        self.calls = []

    def synthesize(self, text):
        self.calls.append(text)
        if self.errors:
            raise self.errors.pop(0)
        return SynthesisResult(audio=b"ID3" + text.encode(), extension="mp3", characters=len(text),
                               provider="elevenlabs", voice_id=VOICE, model_id="m", commercial_use_allowed=False,
                               attribution="ElevenLabs", license_note="test")


@override_settings(TTS_PROVIDER="elevenlabs", ELEVENLABS_VOICE_ID=VOICE, TTS_AUTO_ENQUEUE=True)
class AudioEngineBase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.media, ignore_errors=True)


class StorageTests(AudioEngineBase):
    def test_audio_uses_its_own_storage(self):
        from audio.models import audio_storage
        field = AudioResource._meta.get_field("file")
        self.assertIs(field._storage_callable, audio_storage)  # resolved from settings.STORAGES["audio"] at start-up
        memory = InMemoryStorage()
        with mock.patch.object(field, "storage", memory):
            audio = AudioResource(vocabulary=self.word, license_note="t")
            audio.file.save("x.mp3", ContentFile(b"ID3"), save=True)
            self.assertTrue(memory.exists(audio.file.name))
            self.assertFalse(storages["default"].exists(audio.file.name))

    def test_s3_configuration_public_audio_private_uploads(self):
        common = {"bucket_name": "b", "endpoint_url": "https://s3.example.com", "access_key": "k",
                  "secret_key": "s", "region_name": "auto"}
        conf = {"default": {"BACKEND": "storages.backends.s3.S3Storage",
                            "OPTIONS": {**common, "location": "private", "querystring_auth": True}},
                "audio": {"BACKEND": "storages.backends.s3.S3Storage",
                          "OPTIONS": {**common, "location": "public", "querystring_auth": False,
                                      "custom_domain": "cdn.example.com"}},
                "staticfiles": {"BACKEND": "django.core.files.storage.FileSystemStorage"}}
        with override_settings(STORAGES=conf):  # URL building needs no network
            self.assertEqual(storages["audio"].url("audio/a.mp3"), "https://cdn.example.com/public/audio/a.mp3")
            private = storages["default"].url("lesson_pages/p.png")
            self.assertIn("/private/lesson_pages/p.png", private)
            self.assertIn("Signature", private)


class TTSJobTests(AudioEngineBase):
    def new_word(self, arabic="قَلَم"):
        with self.captureOnCommitCallbacks(execute=True):
            return Vocabulary.objects.create(lesson=self.lesson, arabic=arabic, pronunciation_bn="কালাম", meaning_bn="কলম")

    def test_new_word_is_queued_not_synthesised(self):
        w = self.new_word()
        job = TTSJob.objects.get(kind="vocabulary", object_id=w.id)
        self.assertEqual((job.status, job.text, job.voice_id), ("queued", "قَلَم", VOICE))
        self.assertFalse(AudioResource.objects.filter(vocabulary=w).exists())

    def test_worker_synthesises_within_budget(self):
        a, b = self.new_word("قَلَم"), self.new_word("بَاب")
        fake = FakeTTS()
        counts = jobs.run_jobs(budget=5, provider=fake)  # room for the first 5-character text only
        self.assertEqual((counts["done"], len(fake.calls)), (1, 1))
        counts = jobs.run_jobs(budget=100, provider=fake)
        self.assertEqual(counts["done"], 1)
        for w in (a, b):
            job = TTSJob.objects.get(kind="vocabulary", object_id=w.id)
            self.assertEqual(job.status, "done")
            self.assertEqual(job.audio.vocabulary_id, w.id)
        # Saving again without changing the text queues nothing new.
        with self.captureOnCommitCallbacks(execute=True):
            a.save()
        self.assertEqual(TTSJob.objects.filter(status="queued").count(), 0)

    def test_retry_with_backoff_then_fail(self):
        w = self.new_word()
        fake = FakeTTS(errors=[TTSError("busy", retryable=True)] * 3)
        jobs.run_jobs(provider=fake)
        job = TTSJob.objects.get(object_id=w.id, kind="vocabulary")
        self.assertEqual((job.status, job.attempts), ("queued", 1))
        self.assertGreater(job.run_after, timezone.now())
        self.assertEqual(jobs.run_jobs(provider=fake)["done"], 0)  # not due yet: nothing happens
        for _ in range(2):
            TTSJob.objects.filter(pk=job.pk).update(run_after=timezone.now() - timedelta(seconds=1))
            jobs.run_jobs(provider=fake)
        job.refresh_from_db()
        self.assertEqual((job.status, job.attempts), ("failed", 3))
        self.assertIn("busy", job.last_error)

    def test_permanent_error_fails_at_once_and_requeue_works(self):
        w = self.new_word()
        jobs.run_jobs(provider=FakeTTS(errors=[TTSError("needs paid plan", status=402)]))
        job = TTSJob.objects.get(object_id=w.id, kind="vocabulary")
        self.assertEqual((job.status, job.attempts), ("failed", 1))
        self.assertTrue(jobs.enqueue("vocabulary", w))
        job.refresh_from_db()
        self.assertEqual((job.status, job.attempts), ("queued", 0))

    def test_deleted_item_is_skipped(self):
        w = self.new_word()
        Vocabulary.objects.filter(pk=w.pk).delete()
        self.assertEqual(jobs.run_jobs(provider=FakeTTS())["skipped"], 1)

    def test_changed_text_replaces_old_audio(self):
        w = self.new_word("قَلَم")
        jobs.run_jobs(provider=FakeTTS())
        old = AudioResource.objects.get(vocabulary=w)
        w.arabic = "قَلَمٌ"
        with self.captureOnCommitCallbacks(execute=True):
            w.save()
        self.assertEqual(TTSJob.objects.get(object_id=w.id, kind="vocabulary").status, "queued")
        jobs.run_jobs(provider=FakeTTS())
        current = AudioResource.objects.get(vocabulary=w)
        self.assertNotEqual(current.pk, old.pk)
        self.assertEqual(current.text, "قَلَمٌ")

    @override_settings(TTS_AUTO_ENQUEUE=False)
    def test_auto_enqueue_can_be_switched_off(self):
        self.new_word()
        self.assertFalse(TTSJob.objects.exists())

    def test_enqueue_api_content_roles_only(self):
        payload = {"kind": "vocabulary", "object_id": self.word.id}
        self.login()
        self.assertEqual(self.client.post("/api/v1/audio/jobs/enqueue/", payload, format="json").status_code, 403)
        self.login(self.staff)
        TTSJob.objects.all().delete()
        r = self.client.post("/api/v1/audio/jobs/enqueue/", payload, format="json")
        self.assertEqual((r.status_code, r.data["status"]), (201, "queued"))
        self.assertEqual(self.client.post("/api/v1/audio/jobs/enqueue/", payload, format="json").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/audio/jobs/?status=queued").data["count"], 1)


class OkSTT:
    name = "ok"

    def transcribe(self, data, *, filename, content_type):
        return stt.Transcript(text="السلام عليكم", provider="ok")


class DownSTT:
    name = "down"

    def transcribe(self, data, *, filename, content_type):
        raise stt.STTError("down", retryable=True)


class STTTests(ApiTestCase):
    def upload(self, name="a.webm", size=100):
        return self.client.post("/api/v1/audio/transcribe/",
                                {"audio": SimpleUploadedFile(name, b"x" * size, content_type="audio/webm")},
                                format="multipart")

    @override_settings(STT_PROVIDERS=[])
    def test_not_configured(self):
        self.login()
        r = self.upload()
        self.assertEqual((r.status_code, r.data["error"]["code"]), (503, "stt_unavailable"))

    @override_settings(STT_PROVIDERS=["down", "ok"], STT_MAX_UPLOAD_MB=1)
    def test_fallback_chain_and_validation(self):
        with mock.patch.dict(stt.PROVIDERS, {"down": DownSTT, "ok": OkSTT}):
            self.assertEqual(self.upload().status_code, 401)  # login required
            self.login()
            r = self.upload()
            self.assertEqual((r.status_code, r.data["text"], r.data["provider"]), (200, "السلام عليكم", "ok"))
            self.assertEqual(self.upload("a.exe").status_code, 400)
            self.assertEqual(self.upload(size=2 * 1024 * 1024).status_code, 400)
        with override_settings(STT_PROVIDERS=["down"]), mock.patch.dict(stt.PROVIDERS, {"down": DownSTT}):
            r = self.upload()
            self.assertEqual((r.status_code, r.data["error"]["retryable"]), (503, True))

    @override_settings(ELEVENLABS_API_KEY="k", ELEVENLABS_STT_MODEL="scribe_v1")
    def test_elevenlabs_request(self):
        resp = mock.MagicMock()
        resp.read.return_value = b'{"text": " \\u0645\\u0631\\u062d\\u0628\\u0627 ", "language_code": "ara"}'
        cm = mock.MagicMock()
        cm.__enter__.return_value = resp
        with mock.patch("audio.stt.urllib.request.urlopen", return_value=cm) as op:
            result = stt.ElevenLabsSTT().transcribe(b"RIFF", filename="a.wav", content_type="audio/wav")
        req = op.call_args.args[0]
        self.assertEqual((result.text, result.provider), ("مرحبا", "elevenlabs"))
        self.assertEqual(req.full_url, "https://api.elevenlabs.io/v1/speech-to-text")
        self.assertEqual(req.get_header("Xi-api-key"), "k")
        self.assertIn(b'name="model_id"\r\n\r\nscribe_v1', req.data)
        self.assertIn(b'filename="a.wav"', req.data)
