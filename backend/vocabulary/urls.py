from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("curriculum/vocabulary", views.VocabularyViewSet, basename="vocabulary")
router.register("progress/saved-words", views.SavedWordViewSet, basename="saved-word")

urlpatterns = router.urls
