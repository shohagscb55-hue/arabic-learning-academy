from django.contrib import admin

from .models import CulturalTopic


@admin.register(CulturalTopic)
class CulturalTopicAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "kind", "category", "source_checked_on"]
    list_filter = ["kind", "category"]
    filter_horizontal = ["key_phrases"]
