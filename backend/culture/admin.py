from django.contrib import admin

from courses.admin import PublishableAdmin

from .models import CulturalTopic, CulturalTopicTranslation


class TranslationInline(admin.StackedInline):
    model = CulturalTopicTranslation
    extra = 0


@admin.register(CulturalTopic)
class CulturalTopicAdmin(PublishableAdmin):
    list_display = ["title_bn", "kind", "category", "status", "source_checked_on", "review_state", "deleted_at"]
    list_filter = ["status", "kind", "category"]
    readonly_fields = ["source_checked_by"]
    actions = ["mark_source_checked_today"]

    @admin.display(description="Review")
    def review_state(self, obj):
        due = obj.review_due_on
        return f"{obj.review_status_label()}" + (f" (due {due})" if due else "")

    @admin.action(description="I checked the official source today")
    def mark_source_checked_today(self, request, queryset):
        from django.utils import timezone

        from core.audit import audit
        for topic in queryset:
            if topic.kind == topic.Kind.LEGAL and not topic.source_url:
                self.message_user(request, f"{topic}: add the official source URL first", level="error")
                continue
            topic.source_checked_on = timezone.localdate()
            topic.source_checked_by = request.user
            topic.save()
            audit(request, "culture.source_checked", target=topic, via="admin")
        self.message_user(request, "Done.")
    filter_horizontal = ["key_phrases"]
    inlines = [TranslationInline]
