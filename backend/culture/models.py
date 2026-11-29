from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from core.models import PublishableModel
from core.translation import TranslationBase, mirror_legacy


class CulturalTopic(PublishableModel):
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
    source_checked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                          related_name="+")
    review_interval_days = models.PositiveSmallIntegerField(
        default=180, help_text="Legal topics must be re-checked against the official source this often.")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["category", "order", "id"]

    def clean(self):
        if self.kind == self.Kind.LEGAL and not self.source_url:
            raise ValidationError({"source_url": "Legal topics must cite an official source."})

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        mirror_legacy(self, CulturalTopicTranslation, "topic", {
            "bn": {"title": "title_bn", "body": "body_bn"}, "en": {"title": "title_en"},
        })

    class ReviewStatus(models.TextChoices):
        NOT_REQUIRED = "not_required", "Custom topic (no legal source needed)"
        UNVERIFIED = "unverified", "Source never checked"
        VERIFIED = "verified", "Source checked recently"
        REVIEW_DUE = "review_due", "Re-check overdue"

    @property
    def review_due_on(self):
        """Date by which a legal topic's source must be checked again (None if never checked / not legal)."""
        if self.kind != self.Kind.LEGAL or not self.source_checked_on:
            return None
        return self.source_checked_on + timedelta(days=self.review_interval_days)

    @property
    def review_status(self) -> str:
        if self.kind != self.Kind.LEGAL:
            return self.ReviewStatus.NOT_REQUIRED
        if not (self.source_url and self.source_checked_on):
            return self.ReviewStatus.UNVERIFIED
        if self.review_due_on < timezone.localdate():
            return self.ReviewStatus.REVIEW_DUE
        return self.ReviewStatus.VERIFIED

    def review_status_label(self) -> str:
        return self.ReviewStatus(self.review_status).label

    @property
    def is_verified(self) -> bool:
        return self.review_status in (self.ReviewStatus.NOT_REQUIRED, self.ReviewStatus.VERIFIED)

    def __str__(self):
        return self.title_bn


class CulturalTopicTranslation(TranslationBase):
    topic = models.ForeignKey(CulturalTopic, on_delete=models.CASCADE, related_name="translations")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["topic", "language"], name="uniq_culture_translation")]
