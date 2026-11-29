"""Curriculum content.

Copyright note: Book / BookVolume store bibliographic facts only. Textbook lessons are
references entered by the learner (``Lesson.source_reference``) plus page images the learner
uploads (``LessonPageUpload``, visible only to the uploader). Seeded lesson content is
original teaching material written for this app.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils.text import slugify

from core.models import Level, TimeStampedModel


class Book(TimeStampedModel):
    class Series(models.TextChoices):
        MADINAH = "madinah", "Madinah Arabic Course"
        BAYNA_YADAYK = "bayna_yadayk", "Al-Arabiyyah Bayna Yadayk"
        OTHER = "other", "Other"

    series = models.CharField(max_length=20, choices=Series.choices, db_index=True)
    slug = models.SlugField(max_length=80, unique=True)
    title_en = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200)
    title_bn = models.CharField(max_length=200)
    authors = models.CharField(max_length=300, blank=True)
    publisher = models.CharField(max_length=200, blank=True)
    description_bn = models.TextField(blank=True)
    copyright_note_bn = models.TextField(blank=True)

    class Meta:
        ordering = ["series", "title_en"]

    def __str__(self):
        return self.title_en


class BookVolume(TimeStampedModel):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="volumes")
    number = models.PositiveSmallIntegerField()
    part = models.PositiveSmallIntegerField(null=True, blank=True)
    title_en = models.CharField(max_length=200)
    title_bn = models.CharField(max_length=200)
    edition = models.CharField(max_length=120, blank=True, help_text="Edition the learner uses, e.g. printed year.")
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER)

    class Meta:
        ordering = ["book", "number", "part"]
        constraints = [models.UniqueConstraint(fields=["book", "number", "part"], name="uniq_book_volume_part")]

    def __str__(self):
        return f"{self.book.title_en} – {self.title_en}"


class Course(TimeStampedModel):
    class Track(models.TextChoices):
        FOUNDATIONS = "foundations", "Foundations (alphabet & pronunciation)"
        MADINAH = "madinah", "Madinah Arabic"
        BAYNA_YADAYK = "bayna_yadayk", "Al-Arabiyyah Bayna Yadayk"
        SAUDI = "saudi", "Saudi Spoken Arabic"
        FUSHA = "fusha", "Modern Standard Arabic"

    track = models.CharField(max_length=20, choices=Track.choices, db_index=True)
    slug = models.SlugField(max_length=80, unique=True)
    book = models.ForeignKey(Book, null=True, blank=True, on_delete=models.SET_NULL, related_name="courses")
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
    book_volume = models.ForeignKey(BookVolume, null=True, blank=True, on_delete=models.SET_NULL, related_name="lessons")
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


class Register(models.TextChoices):
    FUSHA = "fusha", "Formal Arabic (Fusha)"
    SAUDI = "saudi", "Saudi dialect"
    BOTH = "both", "Used in both"


class Vocabulary(TimeStampedModel):
    class PartOfSpeech(models.TextChoices):
        NOUN = "noun", "Noun"
        VERB = "verb", "Verb"
        ADJECTIVE = "adjective", "Adjective"
        PRONOUN = "pronoun", "Pronoun"
        PARTICLE = "particle", "Particle"
        PHRASE = "phrase", "Phrase"
        LETTER = "letter", "Letter"
        NUMBER = "number", "Number"

    class Gender(models.TextChoices):
        MASCULINE = "m", "Masculine"
        FEMININE = "f", "Feminine"
        NONE = "", "N/A"

    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.SET_NULL, related_name="vocabulary")
    arabic = models.CharField(max_length=120, help_text="With harakat.")
    arabic_plain = models.CharField(max_length=120, blank=True, db_index=True, help_text="Auto: without harakat.")
    pronunciation_bn = models.CharField(max_length=160, help_text="Pronunciation written in Bengali script.")
    meaning_bn = models.CharField(max_length=240)
    meaning_en = models.CharField(max_length=240, blank=True)
    part_of_speech = models.CharField(max_length=12, choices=PartOfSpeech.choices, default=PartOfSpeech.NOUN)
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True, default="")
    plural_arabic = models.CharField(max_length=120, blank=True)
    root = models.CharField(max_length=20, blank=True)
    register = models.CharField(max_length=8, choices=Register.choices, default=Register.BOTH, db_index=True)
    example_arabic = models.CharField(max_length=300, blank=True)
    example_bn = models.CharField(max_length=300, blank=True)
    topic = models.CharField(max_length=60, blank=True, db_index=True)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER, db_index=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["lesson_id", "order", "id"]
        verbose_name_plural = "vocabulary"

    def save(self, *args, **kwargs):
        from core.arabic import normalize_arabic
        self.arabic_plain = normalize_arabic(self.arabic)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.arabic} – {self.meaning_bn}"


class ArabicExpression(TimeStampedModel):
    """A practical phrase with all eight display fields required by the Saudi module."""

    class Situation(models.TextChoices):
        GREETINGS = "greetings", "Greetings"
        INTRODUCTION = "introduction", "Introducing yourself"
        QUESTIONS = "questions", "Asking questions"
        SHOPPING = "shopping", "Shopping & bargaining"
        RESTAURANT = "restaurant", "Restaurant"
        TRANSPORT = "transport", "Taxi & transportation"
        WORKPLACE = "workplace", "Workplace"
        MANAGER = "manager", "Talking to managers"
        CUSTOMER = "customer", "Talking to customers"
        COLLEAGUE = "colleague", "Talking to colleagues"
        APPOINTMENT = "appointment", "Making appointments"
        DIRECTIONS = "directions", "Asking for directions"
        EMERGENCY = "emergency", "Emergency"
        COURTESY = "courtesy", "Courtesy & thanks"

    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.SET_NULL, related_name="expressions")
    situation = models.CharField(max_length=16, choices=Situation.choices, db_index=True)
    register = models.CharField(max_length=8, choices=Register.choices, default=Register.SAUDI, db_index=True)
    arabic = models.CharField(max_length=300)
    pronunciation_bn = models.CharField(max_length=300)
    meaning_bn = models.CharField(max_length=300)
    meaning_en = models.CharField(max_length=300, blank=True)
    example_arabic = models.CharField(max_length=400, blank=True)
    example_pronunciation_bn = models.CharField(max_length=400, blank=True)
    example_bn = models.CharField(max_length=400, blank=True)
    fusha_equivalent = models.CharField(max_length=300, blank=True)
    saudi_equivalent = models.CharField(max_length=300, blank=True)
    usage_note_bn = models.TextField(blank=True)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER, db_index=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["situation", "order", "id"]

    def clean(self):
        if not (self.fusha_equivalent or self.saudi_equivalent):
            raise ValidationError("Provide the Fusha equivalent, the Saudi equivalent, or both.")

    def __str__(self):
        return self.arabic


class AudioResource(TimeStampedModel):
    """Recorded pronunciation. When none exists the frontend falls back to browser TTS."""

    vocabulary = models.ForeignKey(Vocabulary, null=True, blank=True, on_delete=models.CASCADE, related_name="audio")
    expression = models.ForeignKey(ArabicExpression, null=True, blank=True, on_delete=models.CASCADE, related_name="audio")
    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.CASCADE, related_name="audio")
    file = models.FileField(
        upload_to="audio/%Y/%m/",
        validators=[FileExtensionValidator(["mp3", "ogg", "wav", "m4a", "webm"])],
    )
    speaker = models.CharField(max_length=120, blank=True)
    dialect = models.CharField(max_length=8, choices=Register.choices, default=Register.FUSHA)
    license_note = models.CharField(max_length=300, help_text="Who recorded it / licence. Required.")

    def clean(self):
        if not any([self.vocabulary_id, self.expression_id, self.lesson_id]):
            raise ValidationError("Audio must belong to a word, an expression or a lesson.")

    def __str__(self):
        return self.file.name


def _upload_to(instance, filename):
    return f"lesson_pages/user_{instance.user_id}/{filename}"


class LessonPageUpload(TimeStampedModel):
    """A page of a legally owned textbook, uploaded by the learner for their own study."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="page_uploads")
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="page_uploads")
    image = models.FileField(upload_to=_upload_to, validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])])
    page_number = models.PositiveIntegerField(null=True, blank=True)
    note_bn = models.TextField(blank=True)
    ownership_confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["lesson", "page_number", "id"]

    def clean(self):
        if not self.ownership_confirmed:
            raise ValidationError("Confirm that you legally own this book.")


class CulturalTopic(TimeStampedModel):
    class Kind(models.TextChoices):
        CUSTOM = "custom", "Cultural custom"
        LEGAL = "legal", "Legal requirement"

    class Category(models.TextChoices):
        GREETINGS = "greetings", "Greetings & hospitality"
        COMMUNICATION = "communication", "Respectful communication"
        MAJLIS = "majlis", "Majlis etiquette"
        CLOTHING = "clothing", "Traditional clothing"
        FOOD = "food", "Food culture"
        WORKPLACE = "workplace", "Workplace manners"
        PUBLIC = "public", "Public behaviour"
        SOCIAL = "social", "Social customs"
        RAMADAN = "ramadan", "Ramadan etiquette"
        PRAYER = "prayer", "Prayer-time awareness"
        LAWS = "laws", "Laws & regulations"

    slug = models.SlugField(max_length=100, unique=True)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.CUSTOM, db_index=True)
    category = models.CharField(max_length=16, choices=Category.choices, db_index=True)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    title_en = models.CharField(max_length=200, blank=True)
    body_bn = models.TextField()
    key_phrases = models.ManyToManyField(ArabicExpression, blank=True, related_name="cultural_topics")
    source_name = models.CharField(max_length=200, blank=True)
    source_url = models.URLField(blank=True)
    source_checked_on = models.DateField(null=True, blank=True, help_text="Date the official source was last checked.")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["category", "order", "id"]

    def clean(self):
        if self.kind == self.Kind.LEGAL and not self.source_url:
            raise ValidationError({"source_url": "Legal topics must cite an official source."})

    @property
    def is_verified(self) -> bool:
        return self.kind != self.Kind.LEGAL or bool(self.source_url and self.source_checked_on)

    def __str__(self):
        return self.title_bn
