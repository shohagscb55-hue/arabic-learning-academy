from django.conf import settings
from django.db import models


class PushDevice(models.Model):
    """An app installation that can receive push notifications (Expo push token)."""

    class Platform(models.TextChoices):
        ANDROID = "android", "Android"
        IOS = "ios", "iOS"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_devices")
    token = models.CharField(max_length=200, unique=True, help_text="ExponentPushToken[...]")
    platform = models.CharField(max_length=8, choices=Platform.choices, default=Platform.ANDROID)
    app_version = models.CharField(max_length=20, blank=True)
    reminders = models.BooleanField(default=True, help_text="Daily study reminder")
    active = models.BooleanField(default=True, help_text="False once Expo reports the token as unregistered")
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_seen_at"]

    def __str__(self):
        return f"{self.user_id} {self.platform}"


class PushMessage(models.Model):
    """A sent push notification (one row per device), kept for debugging delivery problems."""

    device = models.ForeignKey(PushDevice, on_delete=models.CASCADE, related_name="messages")
    kind = models.CharField(max_length=30)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300)
    ticket_status = models.CharField(max_length=20, blank=True)
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
