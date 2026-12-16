from django.contrib import admin

from .models import ArabicLetter, TypingLesson, TypingLetterStat, TypingProgress, TypingSession


@admin.register(ArabicLetter)
class ArabicLetterAdmin(admin.ModelAdmin):
    list_display = ["character", "letter_name_ar", "bengali_pronunciation", "kind", "is_difficult", "has_audio",
                    "is_active", "order"]
    list_filter = ["kind", "is_difficult", "is_active"]
    list_editable = ["is_active", "order"]
    search_fields = ["character", "letter_name_ar", "bengali_pronunciation"]

    @admin.display(boolean=True, description="audio")
    def has_audio(self, obj):
        return bool(obj.audio_file)


@admin.register(TypingLesson)
class TypingLessonAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "level", "order", "target_text", "strict", "has_audio", "is_active"]
    list_filter = ["level", "strict", "is_active"]
    list_editable = ["order", "is_active"]
    search_fields = ["title_bn", "target_text", "bengali_meaning"]

    @admin.display(boolean=True, description="audio")
    def has_audio(self, obj):
        return bool(obj.audio_file)


@admin.register(TypingSession)
class TypingSessionAdmin(admin.ModelAdmin):
    list_display = ["user", "mode", "lesson", "words_per_minute", "accuracy", "duration_seconds", "completed_at"]
    list_filter = ["mode"]
    raw_id_fields = ["user", "lesson"]
    readonly_fields = ["completed_at"]


@admin.register(TypingProgress)
class TypingProgressAdmin(admin.ModelAdmin):
    list_display = ["user", "lesson", "completed", "best_speed", "best_accuracy", "attempts", "last_practiced_at"]
    list_filter = ["completed"]
    raw_id_fields = ["user", "lesson"]


@admin.register(TypingLetterStat)
class TypingLetterStatAdmin(admin.ModelAdmin):
    list_display = ["user", "character", "attempts", "mistakes", "updated_at"]
    search_fields = ["user__username", "character"]
    raw_id_fields = ["user"]
