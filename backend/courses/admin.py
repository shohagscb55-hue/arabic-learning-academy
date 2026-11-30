from django.contrib import admin

from vocabulary.models import Vocabulary

from .models import LessonBlock, Chapter, Course, CourseTranslation, Lesson, LessonTranslation, Unit


class PublishableAdmin(admin.ModelAdmin):
    """Shows soft-deleted rows too (marked), with bulk publish / unpublish / delete / restore actions.

    Teachers (authors without publishing rights) edit drafts and submit them for review; publishing,
    editing published rows and deleting are for content managers and admins.
    """

    actions = ["submit_for_review", "publish", "unpublish", "soft_delete", "restore"]
    PUBLISHER_ACTIONS = {"publish", "unpublish", "soft_delete", "restore"}

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.can_publish:
            for name in self.PUBLISHER_ACTIONS:
                actions.pop(name, None)
        return actions

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if not request.user.can_publish:
            fields += [f for f in ("status", "published_at", "deleted_at") if f not in fields]
        return fields

    def has_change_permission(self, request, obj=None):
        if obj is not None and not request.user.can_publish and obj.status in ("published", "archived"):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.can_publish and super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        if not request.user.can_publish and not change:
            obj.status = "draft"  # new content from authors always starts as a draft
        super().save_model(request, obj, form, change)

    @admin.action(description="Submit selected for review")
    def submit_for_review(self, request, queryset):
        from core.workflow import transition
        done = 0
        for obj in queryset.filter(status="draft"):
            transition(obj, "submit", request.user, request=request)
            done += 1
        self.message_user(request, f"{done} item(s) submitted for review.")

    @admin.action(description="Publish selected")
    def publish(self, request, queryset):
        from core.workflow import transition
        for obj in queryset.exclude(status="published"):
            transition(obj, "publish", request.user, request=request)

    @admin.action(description="Move selected back to draft")
    def unpublish(self, request, queryset):
        queryset.update(status="draft")

    @admin.action(description="Soft-delete selected (hidden everywhere, restorable)")
    def soft_delete(self, request, queryset):
        for obj in queryset:
            obj.soft_delete()

    @admin.action(description="Restore selected")
    def restore(self, request, queryset):
        for obj in queryset:
            obj.restore()


class CourseTranslationInline(admin.TabularInline):
    model = CourseTranslation
    extra = 0
    help_text = "bn/en rows mirror the fields above; add Arabic or other languages here."


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0


@admin.register(Course)
class CourseAdmin(PublishableAdmin):
    list_display = ["title_bn", "track", "level", "status", "is_free", "order", "deleted_at"]
    list_filter = ["track", "level", "status", "is_free"]
    inlines = [CourseTranslationInline, UnitInline]


class ChapterInline(admin.TabularInline):
    model = Chapter
    extra = 0
    fields = ["slug", "title_bn", "order", "book_volume", "source_page_range", "textbook_verified"]


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "course", "order"]
    list_filter = ["course"]
    inlines = [ChapterInline]


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "unit", "order", "book_volume", "textbook_verified"]
    list_filter = ["unit__course", "textbook_verified"]


class VocabularyInline(admin.TabularInline):
    model = Vocabulary
    extra = 0
    fields = ["arabic", "pronunciation_bn", "meaning_bn", "part_of_speech", "order"]


class LessonTranslationInline(admin.StackedInline):
    model = LessonTranslation
    extra = 0


class LessonBlockInline(admin.StackedInline):
    model = LessonBlock
    fk_name = "lesson"
    extra = 0
    fields = ["order", "kind", "title_bn", "title_en", "body_bn", "body_en", "vocabulary", "expressions", "dialogue",
              "exercise", "audio", "review_lessons"]
    autocomplete_fields = ["vocabulary", "expressions", "review_lessons"]
    ordering = ["order", "id"]


@admin.register(Lesson)
class LessonAdmin(PublishableAdmin):
    list_display = ["title_bn", "chapter", "skill", "status", "order", "created_by", "deleted_at"]
    list_filter = ["status", "skill", "chapter__unit__course__track"]
    search_fields = ["title_bn", "title_en"]
    inlines = [LessonTranslationInline, LessonBlockInline, VocabularyInline]
