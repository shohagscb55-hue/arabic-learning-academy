from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
# "vocabulary/saved" before "vocabulary/<pk>".
router.register("vocabulary/saved", views.SavedWordViewSet, basename="saved-word")
router.register("vocabulary", views.VocabularyViewSet, basename="vocabulary")

urlpatterns = router.urls
