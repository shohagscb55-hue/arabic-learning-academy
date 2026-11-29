from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class User(AbstractUser):
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=120, blank=True)

    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return self.display_name or self.username


class LearningGoal(models.TextChoices):
    UNDERSTAND_SAUDIS = "understand_saudis", "Understand Saudi people"
    SPEAK_SAUDI = "speak_saudi", "Speak Saudi Arabic"
    UNDERSTAND_FUSHA = "understand_fusha", "Understand formal Arabic"
    WORK = "work", "Communicate at work"
    CULTURE = "culture", "Understand Saudi culture"
    READING = "reading", "Read and understand Arabic texts"


class LearningProfile(TimeStampedModel):
    class ArabicLevel(models.TextChoices):
        ABSOLUTE_BEGINNER = "absolute_beginner", "Absolute beginner"
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    class EnglishLevel(models.TextChoices):
        NONE = "none", "None"
        BASIC = "basic", "Basic"
        GOOD = "good", "Good"

    class AddressForm(models.TextChoices):
        MASCULINE = "m", "Masculine"
        FEMININE = "f", "Feminine"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    address_form = models.CharField(
        max_length=1, choices=AddressForm.choices, default=AddressForm.MASCULINE,
        help_text="Grammatical gender the teacher uses when addressing the learner in Arabic.",
    )
    native_language = models.CharField(max_length=40, default="Bengali")
    nationality = models.CharField(max_length=60, default="Bangladeshi")
    current_country = models.CharField(max_length=60, default="Saudi Arabia")
    arabic_level = models.CharField(max_length=24, choices=ArabicLevel.choices, default=ArabicLevel.ABSOLUTE_BEGINNER)
    english_level = models.CharField(max_length=8, choices=EnglishLevel.choices, default=EnglishLevel.BASIC)
    goals = models.JSONField(default=list, blank=True)
    show_english = models.BooleanField(default=False, help_text="Show optional English translations.")
    show_harakat = models.BooleanField(default=True, help_text="Show Arabic vowel marks.")
    daily_target_minutes = models.PositiveSmallIntegerField(
        default=45, validators=[MinValueValidator(5), MaxValueValidator(240)]
    )
    speech_rate = models.FloatField(default=0.8, validators=[MinValueValidator(0.5), MaxValueValidator(1.5)])
    ai_difficulty = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="Adaptive difficulty used by the AI teacher (1 = absolute beginner).",
    )

    def clean(self):
        bad = [g for g in self.goals or [] if g not in set(LearningGoal.values)]
        if bad:
            raise ValidationError({"goals": f"Unknown goals: {bad}"})

    def __str__(self):
        return f"Profile of {self.user}"
