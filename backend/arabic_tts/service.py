"""Queueing, the audio cache and the worker's single step. Web requests only queue; the worker synthesises."""
import hashlib
import logging
import re
import unicodedata
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import F
from django.urls import reverse
from django.utils import timezone

from .models import Dialect, SpeechRequest, TTSAudio, TTSVoice
from .providers import ProviderUnavailable, get_provider

logger = logging.getLogger(__name__)
HEARTBEAT_KEY = "arabic_tts:worker:heartbeat"
MAX_ATTEMPTS = 2
AUDIO_SALT = "arabic_tts.audio"


class SpeechError(Exception):
    def __init__(self, code: str, message_bn: str, status: int = 400):
        super().__init__(code)
        self.code, self.message_bn, self.status = code, message_bn, status


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").replace("ـ", "")
    return re.sub(r"\s+", " ", text).strip()


def make_cache_key(text: str, dialect: str, voice: TTSVoice, model_version: str, speed: Decimal, fmt: str) -> str:
    raw = "\x1f".join([normalize_text(text), dialect, voice.voice_name, model_version, f"{speed:.2f}", fmt])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def default_voice(dialect: str) -> TTSVoice | None:
    return (TTSVoice.objects.select_related("model")
            .filter(dialect=dialect, enabled=True, verified=True, model__enabled=True)
            .order_by("model__experimental", "speaker_id").first())


def resolve_voice(voice_name: str | None, dialect: str) -> TTSVoice:
    if voice_name:
        voice = TTSVoice.objects.select_related("model").filter(voice_name=voice_name).first()
        if voice is None or not voice.usable:
            raise SpeechError("voice_unavailable", "এই কণ্ঠটি এখন চালু নেই।", 400)
        if voice.dialect != dialect:
            raise SpeechError("dialect_unsupported", _dialect_message(dialect), 400)
        return voice
    voice = default_voice(dialect)
    if voice is None:
        raise SpeechError("dialect_unsupported", _dialect_message(dialect), 400)
    return voice


def _dialect_message(dialect: str) -> str:
    if dialect == Dialect.SAUDI:
        return ("সৌদি কথ্য আরবির জন্য বিনামূল্যের কোনো কণ্ঠ এখনো নেই। বর্তমান কণ্ঠটি শুধু শুদ্ধ আরবি (ফুসহা) পড়ে — "
                "সৌদি বাক্যকে আমরা চুপচাপ ফুসহায় বদলে পড়াই না।")
    return "এই উপভাষার জন্য কোনো চালু কণ্ঠ নেই।"


def prepare(text: str, dialect: str, voice_name: str | None, speed: Decimal):
    """Validate a request: (normalised text, voice, model version, cache key). Raises SpeechError."""
    text = normalize_text(text)
    if not text:
        raise SpeechError("validation_error", "আরবি লেখা দিন।")
    if len(text) > settings.TTS_MAX_CHARS:
        raise SpeechError("text_too_long", f"লেখা অনেক বড়। সর্বোচ্চ {settings.TTS_MAX_CHARS} অক্ষর দিন।")
    if not re.search(r"[\u0621-\u064A]", text):
        raise SpeechError("validation_error", "লেখায় কোনো আরবি শব্দ নেই।")
    voice = resolve_voice(voice_name, dialect)
    version = get_provider(voice.model.key).version
    return text, voice, version, make_cache_key(text, dialect, voice, version, speed, "wav")


def is_ready(key: str) -> bool:
    """Audio for this cache key is already made (serving it costs nothing)."""
    return TTSAudio.objects.filter(cache_key=key, status=TTSAudio.Status.DONE).exists()


def request_speech(user, text: str, *, dialect: str = Dialect.MSA, voice_name: str | None = None,
                   speed: Decimal = Decimal("1.00"), history: bool = True) -> tuple[TTSAudio, bool]:
    """Find or queue audio for the text. Returns (audio, created). Never synthesises in the request."""
    text, voice, version, key = prepare(text, dialect, voice_name, speed)
    with transaction.atomic():
        audio, created = TTSAudio.objects.get_or_create(
            cache_key=key, defaults={"text": text, "dialect": dialect, "voice": voice, "speed": speed,
                                     "model_version": version})
        if not created:
            if audio.status == TTSAudio.Status.FAILED and audio.attempts < MAX_ATTEMPTS + 2:
                audio.status, audio.error = TTSAudio.Status.QUEUED, ""  # a learner asked again: one more try
            audio.hits = F("hits") + 1
            audio.last_used_at = timezone.now()
            audio.save(update_fields=["status", "error", "hits", "last_used_at"])
            audio.refresh_from_db()
        if user is not None and history:
            SpeechRequest.objects.create(user=user, audio=audio)
    return audio, created


def audio_url(request, audio: TTSAudio) -> str | None:
    """A signed path (/api/v1/tts/audio/…/) that works without a login header, valid TTS_URL_MAX_AGE seconds."""
    if audio.status != TTSAudio.Status.DONE or not audio.file:
        return None
    # Relative on purpose: behind the website's proxy Django does not know the public host name.
    return reverse("tts-audio", args=[signing.dumps(str(audio.pk), salt=AUDIO_SALT, compress=False)])


def audio_from_token(token: str) -> TTSAudio | None:
    try:
        pk = signing.loads(token, salt=AUDIO_SALT, max_age=settings.TTS_URL_MAX_AGE)
    except signing.BadSignature:
        return None
    return TTSAudio.objects.filter(pk=pk, status=TTSAudio.Status.DONE).first()


# ---- worker -------------------------------------------------------------------------------------------------

def heartbeat(state: str = "idle"):
    cache.set(HEARTBEAT_KEY, {"at": timezone.now().isoformat(), "state": state}, timeout=300)


def worker_status() -> dict:
    beat = cache.get(HEARTBEAT_KEY)
    if not beat:
        return {"running": False, "last_seen": None}
    age = (timezone.now() - timezone.datetime.fromisoformat(beat["at"])).total_seconds()
    return {"running": age < 60, "last_seen": beat["at"], "state": beat.get("state", "")}


def queue_length() -> int:
    return TTSAudio.objects.filter(status=TTSAudio.Status.QUEUED).count()


def requeue_stale(minutes: int = 10) -> int:
    """Jobs left "running" by a worker that was killed go back to the queue."""
    return TTSAudio.objects.filter(status=TTSAudio.Status.RUNNING,
                                   started_at__lt=timezone.now() - timedelta(minutes=minutes)).update(
        status=TTSAudio.Status.QUEUED)


def _claim() -> TTSAudio | None:
    for pk in TTSAudio.objects.filter(status=TTSAudio.Status.QUEUED).order_by("created_at").values_list("pk", flat=True)[:5]:
        if TTSAudio.objects.filter(pk=pk, status=TTSAudio.Status.QUEUED).update(
                status=TTSAudio.Status.RUNNING, started_at=timezone.now(), attempts=F("attempts") + 1) == 1:
            return TTSAudio.objects.select_related("voice__model").get(pk=pk)
    return None


def process_next() -> TTSAudio | None:
    """Synthesise the oldest queued audio. Returns it, or None when the queue is empty."""
    audio = _claim()
    if audio is None:
        return None
    try:
        provider = get_provider(audio.voice.model.key)
        result = provider.generate_speech(audio.text, speaker_id=audio.voice.speaker_id, speed=float(audio.speed))
    except Exception as exc:  # noqa: BLE001 - any model error fails this one job, the worker keeps going
        logger.warning("TTS audio %s failed: %s", audio.pk, exc)
        retry = not isinstance(exc, ProviderUnavailable) and audio.attempts < MAX_ATTEMPTS
        audio.status = TTSAudio.Status.QUEUED if retry else TTSAudio.Status.FAILED
        audio.error = str(exc)[:300]
        audio.save(update_fields=["status", "error"])
        return audio
    audio.file.save(f"{audio.cache_key[:16]}.wav", ContentFile(result.wav), save=False)
    audio.status, audio.error, audio.finished_at = TTSAudio.Status.DONE, "", timezone.now()
    audio.duration_s, audio.synthesis_s, audio.tashkeel = result.duration_s, result.seconds, result.tashkeel
    audio.diacritized = " | ".join(result.diacritized)[:2000]
    audio.save()
    return audio


def cleanup(days: int) -> int:
    """Delete generated audio nobody used for `days` days (files too). Returns how many."""
    old = TTSAudio.objects.filter(last_used_at__lt=timezone.now() - timedelta(days=days))
    count = 0
    for audio in old.iterator():
        if audio.file:
            audio.file.delete(save=False)
        audio.delete()
        count += 1
    return count
