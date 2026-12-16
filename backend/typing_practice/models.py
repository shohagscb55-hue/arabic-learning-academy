from django.db import models

from audio.models import audio_storage
from core.models import TimeStampedModel


class ArabicLetter(TimeStampedModel):
    """One typeable Arabic character: a letter, a hamza form / special letter, or a diacritic (haraka).

    Diacritics are listed so the typing page can name them, but they are never spoken as letters.
    The audio files are made by our own free TTS voice (`manage.py typing_generate_audio`).
    """

    class Kind(models.TextChoices):
        LETTER = "letter", "Alphabet letter"
        FORM = "form", "Hamza form / special letter"
        DIACRITIC = "diacritic", "Diacritic (haraka)"

    character = models.CharField(max_length=4, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.LETTER)
    order = models.PositiveSmallIntegerField(default=0)
    letter_name_ar = models.CharField(max_length=60, help_text="Name with full tashkeel, e.g. مِيم")
    bengali_pronunciation = models.CharField(max_length=60, help_text="How the name is said, in Bengali letters")
    transliteration = models.CharField(max_length=30, blank=True)
    sound_bn = models.CharField(max_length=80, blank=True, help_text="The letter's actual sound, e.g. 'ম'")
    sound_note_bn = models.TextField(blank=True, help_text="How to produce a difficult sound")
    is_difficult = models.BooleanField(default=False)
    example_ar = models.CharField(max_length=40, blank=True)
    example_bn = models.CharField(max_length=40, blank=True, help_text="Bengali pronunciation of the example")
    example_meaning_bn = models.CharField(max_length=60, blank=True)
    audio_file = models.FileField(upload_to="audio/letters/", storage=audio_storage, blank=True,
                                  help_text="The letter's name (e.g. مِيم)")
    syllables_audio_file = models.FileField(
        upload_to="audio/letters/", storage=audio_storage, blank=True,
        help_text="The real sound with the three short vowels (مَ مِ مُ) — not an isolated phoneme")
    example_audio_file = models.FileField(upload_to="audio/letters/", storage=audio_storage, blank=True)
    audio_source = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    @property
    def syllables_text(self) -> str:
        """The letter with fatha, kasra and damma, e.g. "مَ، مِ، مُ" (only for alphabet letters, not alif)."""
        if self.kind != self.Kind.LETTER or self.character == "ا":
            return ""
        return "، ".join(self.character + mark for mark in ("َ", "ِ", "ُ"))

    def __str__(self):
        return f"{self.character} {self.letter_name_ar}"


class TypingLesson(TimeStampedModel):
    """One exercise of the 8-level typing course. An empty target_text means free typing (level 8)."""

    class Level(models.IntegerChoices):
        ALPHABET = 1, "বর্ণমালা"
        LETTERS = 2, "আলাদা অক্ষর ও কিবোর্ডের সারি"
        TWO_LETTERS = 3, "দুই অক্ষরের শব্দ"
        THREE_LETTERS = 4, "তিন অক্ষরের শব্দ"
        COMMON_WORDS = 5, "প্রচলিত শব্দ"
        CONVERSATION = 6, "দৈনন্দিন কথাবার্তা"
        SENTENCES = 7, "সম্পূর্ণ বাক্য"
        FREE = 8, "মুক্ত লেখা"

    level = models.PositiveSmallIntegerField(choices=Level.choices, db_index=True)
    order = models.PositiveSmallIntegerField(default=0)
    title_bn = models.CharField(max_length=120)
    target_text = models.TextField(blank=True, help_text="What the learner types (with tashkeel). Empty = free typing.")
    bengali_pronunciation = models.CharField(max_length=300, blank=True)
    bengali_meaning = models.CharField(max_length=300, blank=True)
    instructions_bn = models.TextField(blank=True)
    strict = models.BooleanField(default=False, help_text="Harakat and punctuation must be typed too; otherwise they are ignored.")
    audio_file = models.FileField(upload_to="audio/typing/", storage=audio_storage, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["level", "order", "id"]

    def __str__(self):
        return f"L{self.level}.{self.order} {self.title_bn}"

    @classmethod
    def from_db(cls, db, field_names, values):
        obj = super().from_db(db, field_names, values)
        obj._loaded_target = obj.__dict__.get("target_text")
        return obj

    def save(self, *args, **kwargs):
        # Audio of the old text must never be played for new text: drop it, typing_generate_audio makes it again.
        loaded = getattr(self, "_loaded_target", None)
        if self.pk and loaded is not None and loaded != self.target_text and self.audio_file:
            self.audio_file.delete(save=False)
        super().save(*args, **kwargs)
        self._loaded_target = self.target_text


class TypingSession(models.Model):
    """One finished practice: free typing, a lesson attempt or a timed test. Speed is computed on the server."""

    class Mode(models.TextChoices):
        FREE = "free", "Free typing"
        LESSON = "lesson", "Lesson"
        TEST = "test", "Timed test"

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="typing_sessions")
    lesson = models.ForeignKey(TypingLesson, null=True, blank=True, on_delete=models.SET_NULL, related_name="sessions")
    mode = models.CharField(max_length=8, choices=Mode.choices, db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(auto_now_add=True, db_index=True)
    duration_seconds = models.PositiveIntegerField()
    total_characters = models.PositiveIntegerField(default=0)
    correct_characters = models.PositiveIntegerField(default=0)
    incorrect_characters = models.PositiveIntegerField(default=0)
    words_per_minute = models.DecimalField(max_digits=6, decimal_places=1, default=0,
                                           help_text="(correct characters / 5) per minute")
    characters_per_minute = models.DecimalField(max_digits=7, decimal_places=1, default=0)
    accuracy = models.DecimalField(max_digits=5, decimal_places=1, default=0, help_text="percent")
    finished = models.BooleanField(default=False, help_text="The whole target text was typed.")
    test_minutes = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-completed_at", "-id"]
        indexes = [models.Index(fields=["user", "mode", "-completed_at"])]


class TypingProgress(models.Model):
    """The learner's best result per lesson."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="typing_progress")
    lesson = models.ForeignKey(TypingLesson, on_delete=models.CASCADE, related_name="progress")
    completed = models.BooleanField(default=False)
    best_speed = models.DecimalField(max_digits=6, decimal_places=1, default=0, help_text="best WPM")
    best_accuracy = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    attempts = models.PositiveIntegerField(default=0)
    last_practiced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="uniq_typing_progress")]


class TypingLetterStat(models.Model):
    """Per learner and letter: how often it had to be typed in lessons and tests, how often it went wrong, and
    what was typed instead (e.g. ك for ق). Updated from every saved session."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="typing_letter_stats")
    character = models.CharField(max_length=4)
    attempts = models.PositiveIntegerField(default=0)
    mistakes = models.PositiveIntegerField(default=0)
    typed_instead = models.JSONField(default=dict, blank=True, help_text="{character typed by mistake: count}")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "character"], name="uniq_typing_letter_stat")]
