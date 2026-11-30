from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("audio/jobs", views.TTSJobViewSet, basename="tts-job")

urlpatterns = [path("audio/transcribe/", views.TranscribeView.as_view(), name="transcribe"), *router.urls]
