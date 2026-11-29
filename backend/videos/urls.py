from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("library", views.VideoResourceViewSet, basename="video")
router.register("words", views.VideoWordViewSet, basename="video-word")

urlpatterns = [path("youtube-search/", views.YouTubeSearchView.as_view(), name="youtube-search")] + router.urls
