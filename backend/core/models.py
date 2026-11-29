from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Register(models.TextChoices):
    FUSHA = "fusha", "Formal Arabic (Fusha)"
    SAUDI = "saudi", "Saudi dialect"
    BOTH = "both", "Used in both"


class Level(models.TextChoices):
    BEGINNER = "beginner", "Beginner"
    INTERMEDIATE = "intermediate", "Intermediate"
    ADVANCED = "advanced", "Advanced"
