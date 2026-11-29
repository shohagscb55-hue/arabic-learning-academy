from django.contrib import admin

from .models import (
    ArabicExpression, AudioResource, Book, BookVolume, Course, CulturalTopic, Lesson, LessonPageUpload, Module,
    Vocabulary,
)


class VolumeInline(admin.TabularInline):
    model = BookVolume
    extra = 0


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title_en", "series", "authors"]
    inlines = [VolumeInline]
    prepopulated_fields = {"slug": ["title_en"]}


class ModuleInline(admin.TabularInline):
    model = Module
    extra = 0


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "track", "level", "order", "is_published"]
    list_filter = ["track", "level"]
    inlines = [ModuleInline]


class VocabularyInline(admin.TabularInline):
    model = Vocabulary
    extra = 0
    fields = ["arabic", "pronunciation_bn", "meaning_bn", "part_of_speech", "order"]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "module", "skill", "order", "created_by", "is_published"]
    list_filter = ["skill", "module__course__track"]
    search_fields = ["title_bn", "title_en"]
    inlines = [VocabularyInline]


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "course", "order"]


@admin.register(Vocabulary)
class VocabularyAdmin(admin.ModelAdmin):
    list_display = ["arabic", "pronunciation_bn", "meaning_bn", "register", "topic", "level"]
    list_filter = ["register", "level", "part_of_speech"]
    search_fields = ["arabic", "arabic_plain", "meaning_bn"]


@admin.register(ArabicExpression)
class ArabicExpressionAdmin(admin.ModelAdmin):
    list_display = ["arabic", "meaning_bn", "situation", "register"]
    list_filter = ["situation", "register"]
    search_fields = ["arabic", "meaning_bn"]


@admin.register(CulturalTopic)
class CulturalTopicAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "kind", "category", "source_checked_on"]
    list_filter = ["kind", "category"]
    filter_horizontal = ["key_phrases"]


admin.site.register(BookVolume)
admin.site.register(AudioResource)
admin.site.register(LessonPageUpload)
