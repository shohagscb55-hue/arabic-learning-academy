from django.core.exceptions import ValidationError
from django.conf import settings
from django.core.files.storage import storages
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

from core.models import Register, TimeStampedModel


def audio_storage():
    """Public pronunciation audio: local disk, or an S3-compatible bucket/CDN (settings.STORAGES["audio"])."""
    return storages["audio"]


class AudioResource(TimeStampedModel):
    """Pronunciation audio: a human recording or a stored text-to-speech file.

    When no file exists the clients fall back to device/browser TTS. Licence fields matter: audio
    made on a free TTS plan may not be used on the commercial (public) site.
    """

    class Source(models.TextChoices):
        RECORDED = "recorded", "Human recording"
        TTS = "tts", "Text-to-speech"

    class Purpose(models.TextChoices):
        MAIN = "main", "Main word / phrase"
        EXAMPLE = "example", "Example sentence"

    vocabulary = models.ForeignKey("vocabulary.Vocabulary", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="audio")
    expression = models.ForeignKey("saudi_arabic.ArabicExpression", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="audio")
    lesson = models.ForeignKey("courses.Lesson", null=True, blank=True, on_delete=models.CASCADE, related_name="audio")
    file = models.FileField(
        upload_to="audio/%Y/%m/",
        storage=audio_storage,
        validators=[FileExtensionValidator(["mp3", "ogg", "wav", "m4a", "webm"])],
    )
    purpose = models.CharField(max_length=8, choices=Purpose.choices, default=Purpose.MAIN)
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.RECORDED, db_index=True)
    text = models.CharField(max_length=500, blank=True, help_text="Exact text that was spoken / synthesised.")
    provider = models.CharField(max_length=30, blank=True, help_text="e.g. elevenlabs")
    voice_id = models.CharField(max_length=80, blank=True)
    model_id = models.CharField(max_length=80, blank=True)
    characters = models.PositiveIntegerField(default=0, help_text="Provider characters/credits spent.")
    commercial_use_allowed = models.BooleanField(
        default=False, help_text="False for free-plan TTS: such files must not be used on the public commercial site.")
    attribution = models.CharField(max_length=200, blank=True, help_text="Credit line required by the licence.")
    speaker = models.CharField(max_length=120, blank=True)
    dialect = models.CharField(max_length=8, choices=Register.choices, default=Register.FUSHA)
    license_note = models.CharField(max_length=300, help_text="Who recorded/generated it and under which licence.")

    class Meta:
        # Clients play the first file: main before example ("main" > "example"), recorded before tts.
        ordering = ["-purpose", "source", "id"]
        indexes = [models.Index(fields=["provider", "voice_id"])]

    def clean(self):
        if not any([self.vocabulary_id, self.expression_id, self.lesson_id]):
            raise ValidationError("Audio must belong to a word, an expression or a lesson.")

    def __str__(self):
        return self.file.name


class TTSJob(models.Model):
    """One text-to-speech task in the queue (see audio/jobs.py)."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    kind = models.CharField(max_length=20, help_text="vocabulary, expression, vocabulary_example, expression_example")
    object_id = models.PositiveBigIntegerField()
    text = models.CharField(max_length=500)
    provider = models.CharField(max_length=30)
    voice_id = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.QUEUED, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=300, blank=True)
    run_after = models.DateTimeField(default=timezone.now, db_index=True)
    audio = models.ForeignKey(AudioResource, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    characters = models.PositiveIntegerField(default=0)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+")
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["kind", "object_id", "provider", "voice_id"], name="uniq_tts_job")]

    def __str__(self):
        return f"{self.kind}#{self.object_id} {self.status}"

