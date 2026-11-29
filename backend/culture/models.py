from django.core.exceptions import ValidationError
from django.db import models

from core.models import TimeStampedModel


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
    key_phrases = models.ManyToManyField("saudi_arabic.ArabicExpression", blank=True, related_name="cultural_topics")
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
