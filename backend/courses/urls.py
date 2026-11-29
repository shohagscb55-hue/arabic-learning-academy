from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("courses", views.CourseViewSet, basename="course")
router.register("units", views.UnitViewSet, basename="unit")
router.register("chapters", views.ChapterViewSet, basename="chapter")
router.register("lessons", views.LessonViewSet, basename="lesson")

urlpatterns = router.urls
