from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("progress/lessons", views.LessonProgressViewSet, basename="lesson-progress")
router.register("progress/notes", views.LearningNoteViewSet, basename="note")

urlpatterns = [
    path("progress/dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("progress/goals/today/", views.TodayGoalView.as_view(), name="goal-today"),
    path("progress/goals/history/", views.GoalHistoryView.as_view(), name="goal-history"),
    path("progress/activity/", views.ActivityView.as_view(), name="activity"),
    path("progress/reports/monthly/", views.MonthlyReportView.as_view(), name="monthly-report"),
    path("progress/weak-topics/", views.WeakTopicsView.as_view(), name="weak-topics"),
] + router.urls
