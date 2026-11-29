from django.contrib import admin

from .models import DailyGoal, LearningNote, LearningProgress, LearningStreak, SavedWord


@admin.register(LearningProgress)
class LearningProgressAdmin(admin.ModelAdmin):
    list_display = ["user", "lesson", "status", "best_score_percent", "updated_at"]
    list_filter = ["status"]


@admin.register(DailyGoal)
class DailyGoalAdmin(admin.ModelAdmin):
    list_display = ["user", "date", "words_learned", "lessons_completed", "questions_answered"]


admin.site.register(LearningStreak)
admin.site.register(SavedWord)
admin.site.register(LearningNote)
