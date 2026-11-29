from django.contrib import admin

from .models import AudioResource


@admin.register(AudioResource)
class AudioResourceAdmin(admin.ModelAdmin):
    list_display = ["file", "vocabulary", "expression", "lesson", "dialect", "speaker"]
    list_filter = ["dialect"]
