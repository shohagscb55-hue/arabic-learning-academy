from django.contrib import admin

from courses.admin import PublishableAdmin

from .models import CulturalTopic, CulturalTopicTranslation


class TranslationInline(admin.StackedInline):
    model = CulturalTopicTranslation
    extra = 0


@admin.register(CulturalTopic)
class CulturalTopicAdmin(PublishableAdmin):
    list_display = ["title_bn", "kind", "category", "status", "source_checked_on", "deleted_at"]
    list_filter = ["status", "kind", "category"]
    filter_horizontal = ["key_phrases"]
    inlines = [TranslationInline]
