from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel
from courses.models import Lesson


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
    """One row per learner per day. Default plan: 10+10+10+10+5+5 minutes ("writing" = Arabic typing)."""

    CATEGORIES = ("vocabulary", "grammar", "listening", "speaking", "revision", "writing")
    DEFAULT_TARGETS = {"vocabulary": 10, "grammar": 10, "listening": 10, "speaking": 10, "revision": 5, "writing": 5}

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


class LearningNote(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes")
    title = models.CharField(max_length=200)
    body = models.TextField()
    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.SET_NULL, related_name="notes")
    video = models.ForeignKey("youtube.VideoResource", null=True, blank=True, on_delete=models.SET_NULL, related_name="notes")
    pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ["-pinned", "-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"])]

    def __str__(self):
        return self.title
