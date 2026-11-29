"""Course structure: Course → Module → Lesson (Unit/Chapter restructure follows in the data-model milestone)."""
from django.conf import settings
from django.db import models
from django.utils.text import slugify

from core.models import Level, TimeStampedModel


class Course(TimeStampedModel):
    class Track(models.TextChoices):
        FOUNDATIONS = "foundations", "Foundations (alphabet & pronunciation)"
        MADINAH = "madinah", "Madinah Arabic"
        BAYNA_YADAYK = "bayna_yadayk", "Al-Arabiyyah Bayna Yadayk"
        SAUDI = "saudi", "Saudi Spoken Arabic"
        FUSHA = "fusha", "Modern Standard Arabic"

    track = models.CharField(max_length=20, choices=Track.choices, db_index=True)
    slug = models.SlugField(max_length=80, unique=True)
    book = models.ForeignKey("textbooks.Book", null=True, blank=True, on_delete=models.SET_NULL, related_name="courses")
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    description_bn = models.TextField(blank=True)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER, db_index=True)
    order = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title_bn


class Module(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    slug = models.SlugField(max_length=80)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    description_bn = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["course", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["course", "slug"], name="uniq_module_slug_per_course")]
        indexes = [models.Index(fields=["course", "order"])]

    def __str__(self):
        return f"{self.course.slug}/{self.slug}"


class Lesson(TimeStampedModel):
    class Skill(models.TextChoices):
        ALPHABET = "alphabet", "Alphabet"
        PRONUNCIATION = "pronunciation", "Pronunciation"
        VOCABULARY = "vocabulary", "Vocabulary"
        GRAMMAR = "grammar", "Grammar"
        READING = "reading", "Reading"
        LISTENING = "listening", "Listening"
        SPEAKING = "speaking", "Speaking"
        WRITING = "writing", "Writing"
        CONVERSATION = "conversation", "Conversation"
        CULTURE = "culture", "Culture"

    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons")
    slug = models.SlugField(max_length=100)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    skill = models.CharField(max_length=16, choices=Skill.choices, default=Skill.VOCABULARY, db_index=True)
    topic = models.CharField(max_length=60, blank=True, db_index=True, help_text="e.g. greetings, workplace")
    order = models.PositiveIntegerField(default=0)
    estimated_minutes = models.PositiveSmallIntegerField(default=10)
    explanation_bn = models.TextField(help_text="Main lesson explanation in Bengali (Markdown).")
    explanation_en = models.TextField(blank=True)
    book_volume = models.ForeignKey("textbooks.BookVolume", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="lessons")
    source_reference = models.CharField(
        max_length=200, blank=True, help_text="Learner-entered textbook reference, e.g. 'Book 1, Lesson 3, p. 12'."
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_lessons",
        help_text="Set for learner-created textbook lesson references; null for shared content.",
    )
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["module", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["module", "slug"], name="uniq_lesson_slug_per_module")]
        indexes = [models.Index(fields=["module", "order"])]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title_en or "") or "lesson"
            self.slug = f"{base}-{Lesson.objects.filter(module=self.module).count() + 1}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title_bn
