from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("curriculum/books", views.BookViewSet, basename="book")
router.register("curriculum/editions", views.BookEditionViewSet, basename="edition")
router.register("curriculum/volumes", views.BookVolumeViewSet, basename="volume")
router.register("curriculum/page-uploads", views.LessonPageUploadViewSet, basename="page-upload")

urlpatterns = router.urls
