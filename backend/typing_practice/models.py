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
