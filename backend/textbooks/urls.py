from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
# Specific prefixes first: "books/<slug>/" would otherwise swallow "books/editions/".
router.register("books/editions", views.BookEditionViewSet, basename="edition")
router.register("books/volumes", views.BookVolumeViewSet, basename="volume")
router.register("books/toc", views.TocEntryViewSet, basename="toc-entry")
router.register("books/page-uploads", views.LessonPageUploadViewSet, basename="page-upload")
router.register("books", views.BookViewSet, basename="book")

urlpatterns = router.urls
