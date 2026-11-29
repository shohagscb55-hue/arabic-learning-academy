import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.models import Level, TimeStampedModel

YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_URL_PATTERNS = [
    re.compile(r"(?:youtube\.com/watch\?(?:.*&)?v=)([A-Za-z0-9_-]{11})"),
    re.compile(r"(?:youtu\.be/)([A-Za-z0-9_-]{11})"),
    re.compile(r"(?:youtube\.com/(?:embed|shorts|live)/)([A-Za-z0-9_-]{11})"),
]


def extract_youtube_id(url_or_id: str) -> str | None:
    value = (url_or_id or "").strip()
    if YOUTUBE_ID_RE.match(value):
        return value
    for pattern in _URL_PATTERNS:
        m = pattern.search(value)
        if m:
            return m.group(1)
    return None


class VideoResource(TimeStampedModel):
    class Category(models.TextChoices):
        MADINAH = "madinah", "Madinah Arabic lessons"
        BAYNA_YADAYK = "bayna_yadayk", "Al-Arabiyyah Bayna Yadayk lessons"
        SAUDI = "saudi", "Saudi Arabic dialect"
        PRONUNCIATION = "pronunciation", "Arabic pronunciation"
        CONVERSATION = "conversation", "Conversation practice"
        OTHER = "other", "Other"

    youtube_id = models.CharField(max_length=11, db_index=True)
    title = models.CharField(max_length=300)
    channel = models.CharField(max_length=200)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER, db_index=True)
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.OTHER, db_index=True)
    topic = models.CharField(max_length=100, blank=True, db_index=True)
    thumbnail_url = models.URLField(blank=True)
    notes_bn = models.TextField(blank=True, help_text="Bengali learning notes for this video.")
    transcript = models.TextField(blank=True, help_text="Manually provided transcript (never scraped).")
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="added_videos",
        help_text="Null = shared library video; set = private to the learner who added it.",
    )

    class Meta:
        ordering = ["category", "level", "title"]
        constraints = [models.UniqueConstraint(fields=["added_by", "youtube_id"], name="uniq_video_per_owner")]

    def clean(self):
        if not YOUTUBE_ID_RE.match(self.youtube_id or ""):
            raise ValidationError({"youtube_id": "Invalid YouTube video id."})

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.youtube_id}"

    def __str__(self):
        return self.title


class VideoProgress(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="video_progress")
    video = models.ForeignKey(VideoResource, on_delete=models.CASCADE, related_name="progress")
    watched = models.BooleanField(default=False)
    favorite = models.BooleanField(default=False)
    watched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "video"], name="uniq_video_progress")]


class VideoWord(TimeStampedModel):
    """A word the learner pulled out of a video transcript, with their own Bengali meaning."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="video_words")
    video = models.ForeignKey(VideoResource, on_delete=models.CASCADE, related_name="words")
    arabic = models.CharField(max_length=120)
    pronunciation_bn = models.CharField(max_length=160, blank=True)
    meaning_bn = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["video", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "video", "arabic"], name="uniq_video_word")]
