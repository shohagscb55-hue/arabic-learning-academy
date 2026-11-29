from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel
from curriculum.models import Lesson, Vocabulary


def today() -> date:
    return timezone.localdate()


class LearningProgress(TimeStampedModel):
    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lesson_progress")
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress_records")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)
    best_score_percent = models.PositiveSmallIntegerField(default=0)
    attempts = models.PositiveIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="uniq_progress_user_lesson")]
        indexes = [models.Index(fields=["user", "status"])]


class DailyGoal(TimeStampedModel):
    """One row per learner per day. Default plan: 10+10+10+10+5 minutes."""

    CATEGORIES = ("vocabulary", "grammar", "listening", "speaking", "revision")
    DEFAULT_TARGETS = {"vocabulary": 10, "grammar": 10, "listening": 10, "speaking": 10, "revision": 5}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_goals")
    date = models.DateField(default=today)
    targets = models.JSONField(default=dict)
    minutes_done = models.JSONField(default=dict)
    words_learned = models.PositiveIntegerField(default=0)
    lessons_completed = models.PositiveIntegerField(default=0)
    questions_answered = models.PositiveIntegerField(default=0)
    questions_correct = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["user", "date"], name="uniq_goal_user_date")]

    def save(self, *args, **kwargs):
        if not self.targets:
            self.targets = dict(self.DEFAULT_TARGETS)
        for c in self.CATEGORIES:
            self.minutes_done.setdefault(c, 0)
        super().save(*args, **kwargs)

    @property
    def total_target(self) -> int:
        return sum(self.targets.values())

    @property
    def total_done(self) -> float:
        return sum(min(self.minutes_done.get(c, 0), t) for c, t in self.targets.items())

    @property
    def percent(self) -> int:
        return round(100 * self.total_done / self.total_target) if self.total_target else 0

    @property
    def is_complete(self) -> bool:
        return self.percent >= 100


class LearningStreak(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="streak")
    current = models.PositiveIntegerField(default=0)
    longest = models.PositiveIntegerField(default=0)
    last_active_date = models.DateField(null=True, blank=True)

    def record(self, day: date | None = None) -> None:
        day = day or today()
        if self.last_active_date == day:
            return
        if self.last_active_date == day - timedelta(days=1):
            self.current += 1
        else:
            self.current = 1
        self.longest = max(self.longest, self.current)
        self.last_active_date = day
        self.save()

    @property
    def is_alive(self) -> bool:
        return self.last_active_date is not None and self.last_active_date >= today() - timedelta(days=1)


class SavedWord(TimeStampedModel):
    """Spaced repetition (Leitner boxes 1–5; intervals 1, 2, 4, 8, 16 days)."""

    INTERVALS = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_words")
    vocabulary = models.ForeignKey(Vocabulary, on_delete=models.CASCADE, related_name="saved_by")
    box = models.PositiveSmallIntegerField(default=1)
    due_date = models.DateField(default=today)
    correct_count = models.PositiveIntegerField(default=0)
    wrong_count = models.PositiveIntegerField(default=0)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    personal_note_bn = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["due_date", "box", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "vocabulary"], name="uniq_saved_word")]
        indexes = [models.Index(fields=["user", "due_date"])]

    def review(self, correct: bool) -> None:
        if correct:
            self.box = min(self.box + 1, 5)
            self.correct_count += 1
        else:
            self.box = 1
            self.wrong_count += 1
        self.due_date = today() + timedelta(days=self.INTERVALS[self.box])
        self.last_reviewed_at = timezone.now()
        self.save()

    @property
    def is_mastered(self) -> bool:
        return self.box >= 5


class LearningNote(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes")
    title = models.CharField(max_length=200)
    body = models.TextField()
    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.SET_NULL, related_name="notes")
    video = models.ForeignKey("videos.VideoResource", null=True, blank=True, on_delete=models.SET_NULL, related_name="notes")
    pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ["-pinned", "-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"])]

    def __str__(self):
        return self.title
