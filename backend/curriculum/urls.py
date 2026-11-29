from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("books", views.BookViewSet, basename="book")
router.register("volumes", views.BookVolumeViewSet, basename="volume")
router.register("courses", views.CourseViewSet, basename="course")
router.register("modules", views.ModuleViewSet, basename="module")
router.register("lessons", views.LessonViewSet, basename="lesson")
router.register("vocabulary", views.VocabularyViewSet, basename="vocabulary")
router.register("expressions", views.ArabicExpressionViewSet, basename="expression")
router.register("culture", views.CulturalTopicViewSet, basename="culture")
router.register("page-uploads", views.LessonPageUploadViewSet, basename="page-upload")

urlpatterns = router.urls
