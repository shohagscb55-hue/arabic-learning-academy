from django.contrib import admin

from .models import AudioResource


@admin.register(AudioResource)
class AudioResourceAdmin(admin.ModelAdmin):
    list_display = ["file", "text", "source", "provider", "purpose", "commercial_use_allowed", "characters", "created_at"]
    list_filter = ["source", "provider", "purpose", "commercial_use_allowed", "dialect"]
    search_fields = ["text", "file"]
    readonly_fields = ["characters", "provider", "voice_id", "model_id", "created_at"]
