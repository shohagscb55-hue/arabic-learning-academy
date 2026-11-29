from django.contrib import admin

from .models import VideoProgress, VideoResource, VideoWord


@admin.register(VideoResource)
class VideoResourceAdmin(admin.ModelAdmin):
    list_display = ["title", "channel", "category", "level", "added_by"]
    list_filter = ["category", "level"]
    search_fields = ["title", "channel", "topic"]


admin.site.register(VideoProgress)
admin.site.register(VideoWord)
