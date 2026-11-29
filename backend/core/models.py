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


class Language(models.Model):
    """Languages for interface and content translations. bn is the default explanation language."""

    code = models.CharField(max_length=8, unique=True, help_text="BCP-47 code, e.g. bn, ar, en")
    name_native = models.CharField(max_length=40)
    name_en = models.CharField(max_length=40)
    direction = models.CharField(max_length=3, choices=[("ltr", "Left to right"), ("rtl", "Right to left")], default="ltr")
    is_active = models.BooleanField(default=True)
    is_ui = models.BooleanField(default=True, help_text="Available as an interface language.")
    is_content = models.BooleanField(default=True, help_text="Available for lesson explanations / meanings.")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]

    def __str__(self):
        return f"{self.code} ({self.name_native})"


class PublishStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    IN_REVIEW = "in_review", "In review"
    PUBLISHED = "published", "Published"
    ARCHIVED = "archived", "Archived"


class LiveManager(models.Manager):
    """Default manager: hides soft-deleted rows. Use `all_objects` to include them."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class PublishableModel(TimeStampedModel):
    """Editorial workflow + soft delete for learning content."""

    status = models.CharField(max_length=10, choices=PublishStatus.choices, default=PublishStatus.DRAFT,
                              db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    objects = LiveManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    @property
    def is_published(self) -> bool:
        return self.status == PublishStatus.PUBLISHED and self.deleted_at is None

    def save(self, *args, **kwargs):
        from django.utils import timezone
        if self.status == PublishStatus.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def soft_delete(self):
        from django.utils import timezone
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])

    def restore(self):
        self.deleted_at = None
        self.save(update_fields=["deleted_at", "updated_at"])


class AuditLog(models.Model):
    """Append-only record of security- and admin-relevant actions."""

    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="audit_actions")
    action = models.CharField(max_length=60, db_index=True, help_text="e.g. auth.login, role.grant")
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.CharField(max_length=60, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["target_type", "target_id"])]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} by {self.actor_id}"
