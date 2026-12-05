from django.urls import path

from . import views

urlpatterns = [
    path("tts/voices/", views.VoiceListView.as_view(), name="tts-voices"),
    path("tts/models/", views.ModelListView.as_view(), name="tts-models"),
    path("tts/health/", views.HealthView.as_view(), name="tts-health"),
    path("tts/generate/", views.GenerateView.as_view(), name="tts-generate"),
    path("tts/jobs/<uuid:pk>/", views.JobView.as_view(), name="tts-job"),
    path("tts/history/", views.HistoryView.as_view(), name="tts-history"),
    path("tts/audio/<str:token>/", views.AudioFileView.as_view(), name="tts-audio"),
]
