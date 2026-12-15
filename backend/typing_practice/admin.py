from django.contrib import admin

from .models import ArabicLetter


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
