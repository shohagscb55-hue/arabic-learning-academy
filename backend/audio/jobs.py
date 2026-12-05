"""Text-to-speech job queue.

New or changed words / phrases get a queued TTSJob (automatically on save when TTS_AUTO_ENQUEUE is on, or with
`enqueue_audio`). A worker (`run_tts_jobs`, e.g. every 5 minutes from cron) synthesises them within a
character budget, retries temporary provider errors with back-off, and stores the result as AudioResource.
Nothing is synthesised on a page view, so provider credits are spent once per text.
"""
import logging
from datetime import timedelta
from types import SimpleNamespace

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import AudioResource, TTSJob
from .services import KINDS, Item, _text_for, pending_items, synthesize_and_store
from .tts import PROVIDERS, BaseTTSProvider, TTSError, get_tts_provider

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def provider_identity(name: str | None = None) -> SimpleNamespace:
    """Provider name + voice without needing an API key (enqueueing never calls the provider)."""
    name = name or settings.TTS_PROVIDER
    cls = PROVIDERS.get(name, BaseTTSProvider)
    voice_id = settings.ELEVENLABS_VOICE_ID if name == "elevenlabs" else cls.voice_id
    return SimpleNamespace(name=name, voice_id=voice_id, supports=cls.supports)


def enqueue_pending(kinds: set[str], provider_name: str | None = None) -> int:
    ident = provider_identity(provider_name)
    created = 0
    for item in pending_items(kinds, ident):
        created += enqueue(item.kind, item.obj, provider_name=ident.name, voice_id=ident.voice_id)
    return created


def enqueue(kind: str, obj, *, provider_name: str | None = None, voice_id: str | None = None, requested_by=None) -> bool:
    """Queue one item. Re-queues a failed job; leaves queued/running/done jobs alone. Returns True if queued now."""
    ident = provider_identity(provider_name)
    voice_id = ident.voice_id if voice_id is None else voice_id
    text = _text_for(kind, obj)
    if not text or not PROVIDERS.get(ident.name, BaseTTSProvider).supports(getattr(obj, "register", "fusha")):
        return False
    job, created = TTSJob.objects.get_or_create(
        kind=kind, object_id=obj.pk, provider=ident.name, voice_id=voice_id,
        defaults={"text": text[:500], "requested_by": requested_by})
    if created:
        return True
    if job.status in (TTSJob.Status.FAILED, TTSJob.Status.SKIPPED) or (job.status == TTSJob.Status.DONE and job.text != text[:500]):
        job.status, job.attempts, job.last_error, job.text = TTSJob.Status.QUEUED, 0, "", text[:500]
        job.run_after = timezone.now()
        job.save()
        return True
    return False


def _claim(job_id) -> bool:
    """Atomically move a queued job to running (safe if two workers overlap)."""
    return TTSJob.objects.filter(pk=job_id, status=TTSJob.Status.QUEUED).update(
        status=TTSJob.Status.RUNNING, started_at=timezone.now()) == 1


def run_jobs(*, limit: int = 50, budget: int = 3000, provider=None) -> dict:
    """Process due jobs until `limit` jobs or `budget` characters. Returns counts."""
    counts = {"done": 0, "failed": 0, "retry": 0, "skipped": 0, "characters": 0}
    due = TTSJob.objects.filter(status=TTSJob.Status.QUEUED, run_after__lte=timezone.now())
    if provider is not None:  # a given provider only takes its own jobs
        due = due.filter(provider=provider.name)
    due = due.order_by("run_after", "id")[:limit]
    for job in due:
        if counts["characters"] + len(job.text) > budget:
            break
        model, owner, purpose = KINDS[job.kind]
        obj = model.objects.filter(pk=job.object_id).first()
        if obj is None or _text_for(job.kind, obj) == "":
            job.status, job.last_error = TTSJob.Status.SKIPPED, "item deleted or has no text"
            job.save(update_fields=["status", "last_error", "updated_at"])
            counts["skipped"] += 1
            continue
        if not _claim(job.pk):
            continue
        job.refresh_from_db()
        try:
            prov = provider or get_tts_provider(job.provider)
            item = Item(job.kind, obj, _text_for(job.kind, obj), getattr(obj, "register", "fusha"), owner, purpose)
            if not getattr(prov, "supports", lambda d: True)(item.dialect):
                job.status, job.last_error = TTSJob.Status.SKIPPED, f"{prov.name} cannot say {item.dialect} text"
                job.save(update_fields=["status", "last_error", "updated_at"])
                counts["skipped"] += 1
                continue
            audio = synthesize_and_store(item, prov)
        except TTSError as exc:
            job.attempts += 1
            job.last_error = str(exc)[:300]
            if exc.retryable and job.attempts < MAX_ATTEMPTS:
                job.status = TTSJob.Status.QUEUED
                job.run_after = timezone.now() + timedelta(minutes=5 * 2 ** (job.attempts - 1))
                counts["retry"] += 1
            else:
                job.status = TTSJob.Status.FAILED
                counts["failed"] += 1
            job.save()
            logger.warning("TTS job %s %s: %s", job.pk, job.status, exc)
            continue
        # The text changed since the last recording: the old file is replaced by the new one.
        AudioResource.objects.filter(**{owner: obj}, purpose=purpose, source=AudioResource.Source.TTS,
                                     provider=audio.provider, voice_id=audio.voice_id).exclude(pk=audio.pk).delete()
        job.status, job.audio, job.finished_at = TTSJob.Status.DONE, audio, timezone.now()
        job.characters, job.text = audio.characters, item.text[:500]
        job.attempts += 1
        job.save()
        counts["done"] += 1
        counts["characters"] += audio.characters
    return counts


def auto_enqueue(sender, instance, **kwargs):
    """post_save hook for words and phrases (TTS_AUTO_ENQUEUE). Only queues; nothing is spent here."""
    if not settings.TTS_AUTO_ENQUEUE or kwargs.get("raw"):
        return
    kinds = [k for k, (model, _, _) in KINDS.items() if model is sender]

    def queue():
        ident = provider_identity()
        for kind in kinds:
            _, owner, purpose = KINDS[kind]
            has_audio = AudioResource.objects.filter(**{owner: instance}, purpose=purpose, provider=ident.name,
                                                     voice_id=ident.voice_id, text=_text_for(kind, instance)[:500]).exists()
            if not has_audio:
                enqueue(kind, instance)

    transaction.on_commit(queue)
