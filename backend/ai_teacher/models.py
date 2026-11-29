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
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.FREE)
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
