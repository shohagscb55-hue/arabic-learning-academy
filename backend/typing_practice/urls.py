from django.urls import path

from . import views

urlpatterns = [
    path("typing/letters/", views.LetterListView.as_view(), name="typing-letters"),
    path("typing/words/lookup/", views.WordLookupView.as_view(), name="typing-word-lookup"),
    path("typing/lessons/", views.LessonListView.as_view(), name="typing-lessons"),
    path("typing/lessons/<int:pk>/", views.LessonDetailView.as_view(), name="typing-lesson"),
    path("typing/sessions/", views.SessionListCreateView.as_view(), name="typing-sessions"),
    path("typing/stats/", views.StatsView.as_view(), name="typing-stats"),
    path("typing/progress/", views.ProgressListView.as_view(), name="typing-progress"),
]
