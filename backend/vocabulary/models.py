from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import Level, Register, TimeStampedModel
from core.translation import TranslationBase, mirror_legacy


def _today():
    return timezone.localdate()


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

    lesson = models.ForeignKey("courses.Lesson", null=True, blank=True, on_delete=models.SET_NULL, related_name="vocabulary")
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
        mirror_legacy(self, VocabularyTranslation, "vocabulary", {
            "bn": {"meaning": "meaning_bn", "pronunciation": "pronunciation_bn", "example": "example_bn"},
            "en": {"meaning": "meaning_en"},
        })

    def __str__(self):
        return f"{self.arabic} – {self.meaning_bn}"


class VocabularyTranslation(TranslationBase):
    """Meaning and pronunciation in a learner language (pronunciation written in that language's script)."""

    vocabulary = models.ForeignKey(Vocabulary, on_delete=models.CASCADE, related_name="translations")
    meaning = models.CharField(max_length=240)
    pronunciation = models.CharField(max_length=160, blank=True)
    example = models.CharField(max_length=300, blank=True, help_text="Translation of the example sentence.")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["vocabulary", "language"], name="uniq_vocabulary_translation")]


class SavedWord(TimeStampedModel):
    """Spaced repetition (Leitner boxes 1–5; intervals 1, 2, 4, 8, 16 days)."""

    INTERVALS = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_words")
    vocabulary = models.ForeignKey(Vocabulary, on_delete=models.CASCADE, related_name="saved_by")
    box = models.PositiveSmallIntegerField(default=1)
    due_date = models.DateField(default=_today)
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
        self.due_date = _today() + timedelta(days=self.INTERVALS[self.box])
        self.last_reviewed_at = timezone.now()
        self.save()

    @property
    def is_mastered(self) -> bool:
        return self.box >= 5
