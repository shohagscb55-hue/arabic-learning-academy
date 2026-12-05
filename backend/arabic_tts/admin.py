from django.contrib import admin

from .models import SpeechRequest, TTSAudio, TTSModelConfig, TTSVoice


class VoiceInline(admin.TabularInline):
    model = TTSVoice
    extra = 0
    fields = ["voice_name", "speaker_id", "dialect", "gender", "gender_verified", "verified", "enabled", "quality_rating"]


@admin.register(TTSModelConfig)
class TTSModelConfigAdmin(admin.ModelAdmin):
    list_display = ["key", "name", "version", "license", "enabled", "experimental"]
    list_editable = ["enabled"]
    inlines = [VoiceInline]


@admin.register(TTSVoice)
class TTSVoiceAdmin(admin.ModelAdmin):
    list_display = ["voice_name", "model", "dialect", "gender", "gender_verified", "verified", "enabled", "quality_rating"]
    list_filter = ["model", "dialect", "enabled", "verified"]
    list_editable = ["enabled", "quality_rating"]


@admin.register(TTSAudio)
class TTSAudioAdmin(admin.ModelAdmin):
    list_display = ["text_short", "voice", "status", "tashkeel", "duration_s", "synthesis_s", "hits", "created_at"]
    list_filter = ["status", "tashkeel", "voice"]
    search_fields = ["text", "diacritized"]
    readonly_fields = [f.name for f in TTSAudio._meta.fields]
    actions = ["requeue"]

    @admin.display(description="text")
    def text_short(self, obj):
        return obj.text[:60]

    @admin.action(description="Generate again (re-queue)")
    def requeue(self, request, queryset):
        n = queryset.update(status=TTSAudio.Status.QUEUED, error="", attempts=0)
        self.message_user(request, f"{n} queued again.")

    def has_add_permission(self, request):
        return False


@admin.register(SpeechRequest)
class SpeechRequestAdmin(admin.ModelAdmin):
    list_display = ["user", "audio", "created_at"]
    raw_id_fields = ["user", "audio"]
