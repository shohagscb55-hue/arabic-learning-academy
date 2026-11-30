from django.contrib import admin

from .models import TTSJob, AudioResource


@admin.register(AudioResource)
class AudioResourceAdmin(admin.ModelAdmin):
    list_display = ["file", "text", "source", "provider", "purpose", "commercial_use_allowed", "characters", "created_at"]
    list_filter = ["source", "provider", "purpose", "commercial_use_allowed", "dialect"]
    search_fields = ["text", "file"]
    readonly_fields = ["characters", "provider", "voice_id", "model_id", "created_at"]


@admin.register(TTSJob)
class TTSJobAdmin(admin.ModelAdmin):
    list_display = ["kind", "object_id", "text", "status", "attempts", "provider", "created_at", "finished_at"]
    list_filter = ["status", "kind", "provider"]
    search_fields = ["text"]
    readonly_fields = ["audio", "characters", "started_at", "finished_at", "last_error"]

