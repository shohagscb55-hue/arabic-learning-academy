from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel
from courses.models import Lesson


class Exercise(TimeStampedModel):
    class Kind(models.TextChoices):
        PRACTICE = "practice", "Practice"
        VOCABULARY = "vocabulary", "Vocabulary test"
        LISTENING = "listening", "Listening"
        SPEAKING = "speaking", "Speaking"
        CONVERSATION = "conversation", "Conversation simulation"

    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.CASCADE, related_name="exercises")
    title_bn = models.CharField(max_length=200)
    instructions_bn = models.TextField(blank=True)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.PRACTICE, db_index=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["lesson_id", "order", "id"]

    def __str__(self):
        return self.title_bn


class Question(TimeStampedModel):
    class Kind(models.TextChoices):
        MCQ = "mcq", "Multiple choice"
        AR_TO_BN = "ar_to_bn", "Arabic → Bengali translation"
        BN_TO_AR = "bn_to_ar", "Bengali → Arabic translation"
        FILL_BLANK = "fill_blank", "Fill in the blank"
        SENTENCE_BUILD = "sentence_build", "Sentence construction"
        LISTENING = "listening", "Listening comprehension"
        CONVERSATION = "conversation", "Conversation reply"
        VOCAB = "vocab", "Vocabulary"

    exercise = models.ForeignKey(Exercise, null=True, blank=True, on_delete=models.CASCADE, related_name="questions")
    kind = models.CharField(max_length=16, choices=Kind.choices, db_index=True)
    prompt_bn = models.TextField(help_text="Question / instruction in Bengali.")
    arabic_text = models.CharField(max_length=500, blank=True, help_text="Arabic shown with the question (use ___ for blanks).")
    audio_text = models.CharField(max_length=500, blank=True, help_text="Arabic spoken by TTS for listening questions.")
    explanation_bn = models.TextField(help_text="Why the correct answer is correct (Bengali).")
    topic = models.CharField(max_length=60, blank=True, db_index=True)
    skill = models.CharField(max_length=16, choices=Lesson.Skill.choices, default=Lesson.Skill.VOCABULARY, db_index=True)
    difficulty = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(10)])
    points = models.PositiveSmallIntegerField(default=1)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["exercise_id", "order", "id"]

    @property
    def is_choice(self) -> bool:
        """Answered by picking an option when wrong options exist; otherwise typed and matched against
        the accepted answers. .all() reuses the prefetch cache when answers were prefetched."""
        return any(not a.is_correct for a in self.answers.all())

    def __str__(self):
        return f"[{self.kind}] {self.prompt_bn[:60]}"


class Answer(models.Model):
    """For choice questions: an option. For typed questions: an accepted correct answer."""

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="answers")
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)
    feedback_bn = models.CharField(max_length=500, blank=True, help_text="Shown when this option is chosen.")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["question", "order", "id"]

    def __str__(self):
        return f"{'✓' if self.is_correct else '✗'} {self.text}"


class Exam(TimeStampedModel):
    class Kind(models.TextChoices):
        LESSON = "lesson", "Lesson test"
        WEEKLY = "weekly", "Weekly examination"
        PLACEMENT = "placement", "Placement test"
        CUSTOM = "custom", "Custom"

    title_bn = models.CharField(max_length=200)
    description_bn = models.TextField(blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.CUSTOM, db_index=True)
    questions = models.ManyToManyField(Question, related_name="exams", blank=True)
    time_limit_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    pass_percent = models.PositiveSmallIntegerField(default=70, validators=[MaxValueValidator(100)])
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="exams",
        help_text="Null = shared exam; set = generated for one learner (e.g. weekly).",
    )
    week_start = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "kind", "week_start"], condition=models.Q(kind="weekly"),
                                    name="uniq_weekly_exam_per_user_week"),
        ]

    def __str__(self):
        return self.title_bn


class ExamAttempt(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exam_attempts")
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="attempts")
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField(default=0)
    max_score = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    @property
    def percent(self) -> int:
        return round(100 * self.score / self.max_score) if self.max_score else 0

    @property
    def passed(self) -> bool:
        return self.submitted_at is not None and self.percent >= self.exam.pass_percent


def _today():
    from django.utils import timezone
    return timezone.localdate()


class QuestionReview(models.Model):
    """Revision schedule for a question the learner once got wrong (Leitner boxes 1-5).

    Wrong answer -> box 1, due tomorrow. Correct answer when due -> next box (1, 2, 4, 8, 16 days).
    Correct in box 5 -> mastered (row kept with mastered_at, no longer due).
    """

    INTERVALS = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="question_reviews")
    question = models.ForeignKey("Question", on_delete=models.CASCADE, related_name="reviews")
    box = models.PositiveSmallIntegerField(default=1)
    due_date = models.DateField(default=_today, db_index=True)
    lapses = models.PositiveSmallIntegerField(default=0, help_text="Times answered wrong.")
    last_answered_at = models.DateTimeField(null=True, blank=True)
    mastered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["due_date", "box", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "question"], name="uniq_question_review")]
        indexes = [models.Index(fields=["user", "mastered_at", "due_date"])]


class QuestionResponse(models.Model):
    """Every graded answer, inside an exam or during practice. Feeds weak-topic detection."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="question_responses")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="responses")
    attempt = models.ForeignKey(ExamAttempt, null=True, blank=True, on_delete=models.CASCADE, related_name="responses")
    response_text = models.CharField(max_length=1000, blank=True)
    selected_answer = models.ForeignKey(Answer, null=True, blank=True, on_delete=models.SET_NULL)
    is_correct = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_correct"]), models.Index(fields=["user", "-created_at"])]
        constraints = [
            models.UniqueConstraint(fields=["attempt", "question"], condition=models.Q(attempt__isnull=False),
                                    name="uniq_response_per_attempt_question"),
        ]
