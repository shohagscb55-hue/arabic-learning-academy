from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("lessons", views.LessonProgressViewSet, basename="lesson-progress")
router.register("saved-words", views.SavedWordViewSet, basename="saved-word")
router.register("notes", views.LearningNoteViewSet, basename="note")

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("goals/today/", views.TodayGoalView.as_view(), name="goal-today"),
    path("goals/history/", views.GoalHistoryView.as_view(), name="goal-history"),
    path("activity/", views.ActivityView.as_view(), name="activity"),
    path("reports/monthly/", views.MonthlyReportView.as_view(), name="monthly-report"),
    path("weak-topics/", views.WeakTopicsView.as_view(), name="weak-topics"),
] + router.urls
