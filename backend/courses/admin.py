from django.contrib import admin

from vocabulary.models import Vocabulary

from .models import Course, Lesson, Module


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
