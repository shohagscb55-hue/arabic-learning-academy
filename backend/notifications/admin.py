from django.contrib import admin

from .models import PushDevice, PushMessage


@admin.register(PushDevice)
class PushDeviceAdmin(admin.ModelAdmin):
    list_display = ["user", "platform", "app_version", "reminders", "active", "last_seen_at"]
    list_filter = ["platform", "active", "reminders"]
    readonly_fields = ["token", "created_at", "last_seen_at"]


@admin.register(PushMessage)
class PushMessageAdmin(admin.ModelAdmin):
    list_display = ["created_at", "device", "kind", "ticket_status", "error"]
    list_filter = ["kind", "ticket_status"]
