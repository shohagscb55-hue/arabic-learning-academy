from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("videos/library", views.VideoResourceViewSet, basename="video")
router.register("videos/words", views.VideoWordViewSet, basename="video-word")

urlpatterns = [path("videos/youtube-search/", views.YouTubeSearchView.as_view(), name="youtube-search")] + router.urls
