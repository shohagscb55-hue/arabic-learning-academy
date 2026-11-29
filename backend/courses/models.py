"""Course structure: Course → Unit → Chapter → Lesson.

Chapters can point at a textbook volume; their textbook link is only marked `verified` after an
admin has checked it against the physical edition (no invented chapter names).
"""
from django.conf import settings
from django.db import models
from django.utils.text import slugify

from core.models import Level, PublishableModel, PublishStatus, TimeStampedModel
from core.translation import TranslationBase, mirror_legacy


class Course(PublishableModel):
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
    description_en = models.TextField(blank=True)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER, db_index=True)
    order = models.PositiveIntegerField(default=0)
    is_free = models.BooleanField(default=True, help_text="False = premium content (enforced in the subscriptions milestone).")

    class Meta:
        ordering = ["order", "id"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        mirror_legacy(self, CourseTranslation, "course", {
            "bn": {"title": "title_bn", "description": "description_bn"},
            "en": {"title": "title_en", "description": "description_en"},
        })

    def __str__(self):
        return self.title_bn


class CourseTranslation(TranslationBase):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="translations")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["course", "language"], name="uniq_course_translation")]


class Unit(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="units")
    slug = models.SlugField(max_length=80)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    description_bn = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["course", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["course", "slug"], name="uniq_unit_slug_per_course")]
        indexes = [models.Index(fields=["course", "order"])]

    def __str__(self):
        return f"{self.course.slug}/{self.slug}"


class Chapter(TimeStampedModel):
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="chapters")
    slug = models.SlugField(max_length=80)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    description_bn = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    book_volume = models.ForeignKey("textbooks.BookVolume", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="chapters")
    source_page_range = models.CharField(max_length=40, blank=True, help_text="e.g. 'pp. 12–18' in the linked volume.")
    textbook_verified = models.BooleanField(
        default=False, help_text="True only after an admin checked this chapter against the physical edition.")

    class Meta:
        ordering = ["unit", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["unit", "slug"], name="uniq_chapter_slug_per_unit")]
        indexes = [models.Index(fields=["unit", "order"])]

    def __str__(self):
        return f"{self.unit}/{self.slug}"


class Lesson(PublishableModel):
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

    chapter = models.ForeignKey(Chapter, on_delete=models.CASCADE, related_name="lessons")
    slug = models.SlugField(max_length=100)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    skill = models.CharField(max_length=16, choices=Skill.choices, default=Skill.VOCABULARY, db_index=True)
    topic = models.CharField(max_length=60, blank=True, db_index=True, help_text="e.g. greetings, workplace")
    order = models.PositiveIntegerField(default=0)
    estimated_minutes = models.PositiveSmallIntegerField(default=10)
    explanation_bn = models.TextField(
        blank=True, help_text="Optional introduction (Markdown). The lesson body is its blocks; for learner-created "
                              "textbook references this holds the learner's own notes.")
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
    toc_entry = models.ForeignKey(
        "textbooks.TocEntry", null=True, blank=True, on_delete=models.SET_NULL, related_name="lessons",
        help_text="The textbook lesson this lesson refers to (from a verified table of contents).")

    class Meta:
        ordering = ["chapter", "order", "id"]
        indexes = [models.Index(fields=["chapter", "order"])]
        constraints = [models.UniqueConstraint(fields=["chapter", "slug"], name="uniq_lesson_slug_per_chapter")]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title_en or "") or "lesson"
            self.slug = f"{base}-{Lesson.all_objects.filter(chapter=self.chapter).count() + 1}"
        super().save(*args, **kwargs)
        mirror_legacy(self, LessonTranslation, "lesson", {
            "bn": {"title": "title_bn", "explanation": "explanation_bn"},
            "en": {"title": "title_en", "explanation": "explanation_en"},
        })

    def __str__(self):
        return self.title_bn


class LessonTranslation(TranslationBase):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="translations")
    title = models.CharField(max_length=200)
    explanation = models.TextField(blank=True, help_text="Markdown")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["lesson", "language"], name="uniq_lesson_translation")]


class LessonBlock(TimeStampedModel):
    """One typed piece of a lesson body. Admins compose lessons from blocks without code.

    Text kinds (text, grammar, tip) carry Markdown in body_*; the others point at content rows and may
    add an optional heading/intro. `revision` repeats the words of earlier lessons (review_lessons).
    """

    class Kind(models.TextChoices):
        TEXT = "text", "Explanation"
        GRAMMAR = "grammar", "Grammar rule"
        TIP = "tip", "Tip / Saudi usage note"
        VOCABULARY = "vocabulary", "Vocabulary"
        EXPRESSIONS = "expressions", "Phrases"
        DIALOGUE = "dialogue", "Dialogue"
        AUDIO = "audio", "Audio"
        EXERCISE = "exercise", "Exercise"
        REVISION = "revision", "Revision of earlier lessons"

    TEXT_KINDS = {"text", "grammar", "tip"}

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="blocks")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    order = models.PositiveIntegerField(default=0)
    title_bn = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    body_bn = models.TextField(blank=True, help_text="Markdown")
    body_en = models.TextField(blank=True)
    vocabulary = models.ManyToManyField("vocabulary.Vocabulary", blank=True, related_name="blocks")
    expressions = models.ManyToManyField("saudi_arabic.ArabicExpression", blank=True, related_name="blocks")
    dialogue = models.ForeignKey("saudi_arabic.Dialogue", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="blocks")
    exercise = models.ForeignKey("examinations.Exercise", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="blocks")
    audio = models.ForeignKey("audio.AudioResource", null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="blocks")
    review_lessons = models.ManyToManyField(Lesson, blank=True, related_name="revised_in")

    class Meta:
        ordering = ["lesson", "order", "id"]
        indexes = [models.Index(fields=["lesson", "order"])]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.kind in self.TEXT_KINDS and not self.body_bn.strip():
            raise ValidationError({"body_bn": "Text blocks need a Bengali body."})
        required = {"dialogue": "dialogue", "exercise": "exercise", "audio": "audio"}
        field = required.get(self.kind)
        if field and getattr(self, f"{field}_id") is None:
            raise ValidationError({field: f"A {self.kind} block must point at a {field}."})

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        mirror_legacy(self, LessonBlockTranslation, "block", {
            "bn": {"title": "title_bn", "body": "body_bn"}, "en": {"title": "title_en", "body": "body_en"},
        })

    def __str__(self):
        return f"{self.lesson_id}#{self.order} {self.kind}"


class LessonBlockTranslation(TranslationBase):
    block = models.ForeignKey(LessonBlock, on_delete=models.CASCADE, related_name="translations")
    title = models.CharField(max_length=200, blank=True)
    body = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["block", "language"], name="uniq_block_translation")]


__all__ = ["Course", "CourseTranslation", "Unit", "Chapter", "Lesson", "LessonTranslation", "LessonBlock",
           "LessonBlockTranslation", "PublishStatus"]
