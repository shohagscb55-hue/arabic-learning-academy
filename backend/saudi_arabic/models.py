from django.core.exceptions import ValidationError
from django.db import models

from core.models import Level, PublishableModel, Register
from core.translation import TranslationBase, mirror_legacy


class Region(models.TextChoices):
    GENERAL = "general", "Common across Saudi Arabia"
    NAJDI = "najdi", "Najdi (Riyadh / central)"
    HIJAZI = "hijazi", "Hijazi (Jeddah / Makkah / Madinah)"
    EASTERN = "eastern", "Eastern Province"
    SOUTHERN = "southern", "Southern"


class ArabicExpression(PublishableModel):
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

    lesson = models.ForeignKey("courses.Lesson", null=True, blank=True, on_delete=models.SET_NULL, related_name="expressions")
    situation = models.CharField(max_length=16, choices=Situation.choices, db_index=True)
    register = models.CharField(max_length=8, choices=Register.choices, default=Register.SAUDI, db_index=True)
    region = models.CharField(max_length=10, choices=Region.choices, default=Region.GENERAL, db_index=True,
                              help_text="Where this wording is typical; 'general' if used across the Kingdom.")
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

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        mirror_legacy(self, ExpressionTranslation, "expression", {
            "bn": {"meaning": "meaning_bn", "pronunciation": "pronunciation_bn", "example": "example_bn",
                   "example_pronunciation": "example_pronunciation_bn", "usage_note": "usage_note_bn"},
            "en": {"meaning": "meaning_en"},
        })

    def __str__(self):
        return self.arabic


class ExpressionTranslation(TranslationBase):
    expression = models.ForeignKey(ArabicExpression, on_delete=models.CASCADE, related_name="translations")
    meaning = models.CharField(max_length=300)
    pronunciation = models.CharField(max_length=300, blank=True)
    example = models.CharField(max_length=400, blank=True)
    example_pronunciation = models.CharField(max_length=400, blank=True)
    usage_note = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["expression", "language"], name="uniq_expression_translation")]


class Dialogue(PublishableModel):
    """A short conversation (e.g. at a shop) with line-by-line Arabic, pronunciation and meaning."""

    lesson = models.ForeignKey("courses.Lesson", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="dialogues")
    slug = models.SlugField(max_length=100, unique=True)
    title_bn = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200, blank=True)
    situation = models.CharField(max_length=16, choices=ArabicExpression.Situation.choices, blank=True, db_index=True)
    register = models.CharField(max_length=8, choices=Register.choices, default=Register.FUSHA)
    region = models.CharField(max_length=10, choices=Region.choices, default=Region.GENERAL)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["lesson_id", "order", "id"]

    def __str__(self):
        return self.title_bn


class DialogueLine(models.Model):
    dialogue = models.ForeignKey(Dialogue, on_delete=models.CASCADE, related_name="lines")
    order = models.PositiveIntegerField(default=0)
    speaker_bn = models.CharField(max_length=60)
    arabic = models.CharField(max_length=400)
    pronunciation_bn = models.CharField(max_length=400, blank=True)
    meaning_bn = models.CharField(max_length=400)
    meaning_en = models.CharField(max_length=400, blank=True)

    class Meta:
        ordering = ["dialogue", "order", "id"]
        constraints = [models.UniqueConstraint(fields=["dialogue", "order"], name="uniq_dialogue_line_order")]

    def __str__(self):
        return f"{self.speaker_bn}: {self.arabic[:40]}"
