from django.core.exceptions import ValidationError
from django.db import models

from core.models import Level, Register, TimeStampedModel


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

    lesson = models.ForeignKey("courses.Lesson", null=True, blank=True, on_delete=models.SET_NULL, related_name="expressions")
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
