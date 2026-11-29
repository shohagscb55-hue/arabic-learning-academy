from django.contrib import admin

from vocabulary.models import Vocabulary

from .models import LessonBlock, Chapter, Course, CourseTranslation, Lesson, LessonTranslation, Unit


class PublishableAdmin(admin.ModelAdmin):
    """Shows soft-deleted rows too (marked), with bulk publish / unpublish / delete / restore actions."""

    actions = ["publish", "unpublish", "soft_delete", "restore"]

    def get_queryset(self, request):
        return self.model.all_objects.get_queryset()

    @admin.action(description="Publish selected")
    def publish(self, request, queryset):
        for obj in queryset:
            obj.status = "published"
            obj.save()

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
