from django.contrib import admin

from .models import Answer, Exam, ExamAttempt, Exercise, Question, QuestionResponse


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 2


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ["prompt_bn", "kind", "topic", "skill", "exercise"]
    list_filter = ["kind", "skill"]
    search_fields = ["prompt_bn", "arabic_text", "topic"]
    inlines = [AnswerInline]


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 0
    show_change_link = True
    fields = ["kind", "prompt_bn", "arabic_text", "topic", "order"]


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "lesson", "kind"]
    inlines = [QuestionInline]


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ["title_bn", "kind", "owner", "week_start"]
    filter_horizontal = ["questions"]


admin.site.register(ExamAttempt)
admin.site.register(QuestionResponse)
