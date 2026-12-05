import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class Dialect(models.TextChoices):
    MSA = "msa", "Modern Standard Arabic (Fusha)"
    SAUDI = "saudi", "Saudi dialect"


class TTSModelConfig(TimeStampedModel):
    """One installed (or planned) speech model. Admins can switch it off."""

    key = models.SlugField(max_length=30, unique=True, help_text="tiny_voca, a3s, silma")
    name = models.CharField(max_length=80)
    version = models.CharField(max_length=80, blank=True)
    license = models.CharField(max_length=80, blank=True)
    source_url = models.URLField(blank=True)
    enabled = models.BooleanField(default=False)
    experimental = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["experimental", "key"]

    def __str__(self):
        return self.name


class TTSVoice(TimeStampedModel):
    """A voice a model really has. Gender is only shown when a person listened and confirmed it."""

    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        UNKNOWN = "unknown", "Not known"

    model = models.ForeignKey(TTSModelConfig, on_delete=models.CASCADE, related_name="voices")
    voice_name = models.SlugField(max_length=60, unique=True)
    display_name_ar = models.CharField(max_length=80, blank=True)
    display_name_en = models.CharField(max_length=80, blank=True)
    display_name_bn = models.CharField(max_length=80, blank=True)
    speaker_id = models.PositiveSmallIntegerField(default=0, help_text="The model's own speaker number.")
    language = models.CharField(max_length=8, default="ar")
    dialect = models.CharField(max_length=8, choices=Dialect.choices, default=Dialect.MSA)
    gender = models.CharField(max_length=8, choices=Gender.choices, default=Gender.UNKNOWN)
    gender_verified = models.BooleanField(default=False, help_text="A person listened and confirmed the gender.")
    verified = models.BooleanField(default=False, help_text="A person listened and approved it for learners.")
    enabled = models.BooleanField(default=True)
    quality_rating = models.PositiveSmallIntegerField(null=True, blank=True,
                                                      validators=[MinValueValidator(1), MaxValueValidator(5)])
    sample_audio = models.FileField(upload_to="tts/samples/", blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["model__key", "speaker_id"]

    @property
    def public_gender(self) -> str:
        return self.gender if self.gender_verified else self.Gender.UNKNOWN

    @property
    def usable(self) -> bool:
        return self.enabled and self.verified and self.model.enabled

    def __str__(self):
        return self.voice_name


class TTSAudio(models.Model):
    """Generated speech for one text, voice and setting — made once by the worker, then reused (the cache)."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cache_key = models.CharField(max_length=64, unique=True)
    text = models.TextField()
    dialect = models.CharField(max_length=8, choices=Dialect.choices, default=Dialect.MSA)
    voice = models.ForeignKey(TTSVoice, on_delete=models.CASCADE, related_name="audio")
    model_version = models.CharField(max_length=80)
    speed = models.DecimalField(max_digits=3, decimal_places=2, default=1)
    format = models.CharField(max_length=8, default="wav")
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.QUEUED, db_index=True)
    file = models.FileField(upload_to="tts/%Y/%m/", blank=True)
    duration_s = models.FloatField(null=True, blank=True)
    synthesis_s = models.FloatField(null=True, blank=True)
    tashkeel = models.CharField(max_length=8, blank=True, help_text="given = the text's own vowels, catt = added")
    diacritized = models.TextField(blank=True, help_text="What the voice actually read (for review).")
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    hits = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    last_used_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "generated speech"
        verbose_name_plural = "generated speech"

    def __str__(self):
        return f"{self.text[:40]} ({self.status})"


class SpeechRequest(models.Model):
    """Who asked for which audio (the learner's history; also limits who may poll a job)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="speech_requests")
    audio = models.ForeignKey(TTSAudio, on_delete=models.CASCADE, related_name="requests")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
