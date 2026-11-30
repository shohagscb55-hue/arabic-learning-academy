from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from courses.models import Lesson


class AIConversation(TimeStampedModel):
    class Mode(models.TextChoices):
        FREE = "free", "Ask the teacher"
        LESSON = "lesson", "Teach a lesson"
        ROLEPLAY = "roleplay", "Saudi conversation role-play"
        QUIZ = "quiz", "One-at-a-time exercises"
        GRAMMAR = "grammar", "Grammar help and sentence correction"
        PRONUNCIATION = "pronunciation", "Pronunciation coach"
        REVIEW = "review", "Revise my mistakes and saved words"

    class Scenario(models.TextChoices):
        NONE = "", "None"
        TAXI = "taxi", "Taxi"
        SHOP = "shop", "Shop / bargaining"
        RESTAURANT = "restaurant", "Restaurant"
        MANAGER = "manager", "Talking to the manager"
        CUSTOMER = "customer", "Serving a customer"
        COLLEAGUE = "colleague", "Colleague at work"
        DOCTOR = "doctor", "Clinic / doctor"
        DIRECTIONS = "directions", "Asking directions"
        NEIGHBOUR = "neighbour", "Meeting a neighbour"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_conversations")
    title = models.CharField(max_length=200, blank=True)
    mode = models.CharField(max_length=16, choices=Mode.choices, default=Mode.FREE)
    scenario = models.CharField(max_length=12, choices=Scenario.choices, blank=True, default="")
    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_conversations")
    provider = models.CharField(max_length=20, blank=True)
    model_name = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"])]

    def __str__(self):
        return self.title or f"Conversation {self.pk}"


class AIMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "Learner"
        ASSISTANT = "assistant", "Teacher"

    conversation = models.ForeignKey(AIConversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    class InputMode(models.TextChoices):
        TEXT = "text", "Typed"
        SPEECH = "speech", "Speech recognition transcript"

    input_mode = models.CharField(max_length=10, choices=InputMode.choices, default=InputMode.TEXT)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]


class AIUsage(models.Model):
    """One row per provider call (successful, refused or failed): the cost ledger behind quotas and reports."""

    class Status(models.TextChoices):
        OK = "ok", "Answered"
        REFUSED = "refused", "Declined by safety classifier"
        ERROR = "error", "Provider error"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_usage")
    conversation = models.ForeignKey(AIConversation, null=True, blank=True, on_delete=models.SET_NULL, related_name="usage")
    message = models.ForeignKey(AIMessage, null=True, blank=True, on_delete=models.SET_NULL, related_name="usage")
    provider = models.CharField(max_length=20)
    model = models.CharField(max_length=60, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OK)
    error_code = models.CharField(max_length=40, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cache_read_tokens = models.PositiveIntegerField(default=0)
    cache_write_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=10, decimal_places=6, default=0,
                                   help_text="Estimate from settings.AI_PRICES; the invoice is authoritative.")
    latency_ms = models.PositiveIntegerField(default=0)
    used_fallback = models.BooleanField(default=False, help_text="Answered by the fallback model.")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "created_at"])]
