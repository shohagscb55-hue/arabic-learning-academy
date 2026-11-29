from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("curriculum/courses", views.CourseViewSet, basename="course")
router.register("curriculum/units", views.UnitViewSet, basename="unit")
router.register("curriculum/chapters", views.ChapterViewSet, basename="chapter")
router.register("curriculum/lessons", views.LessonViewSet, basename="lesson")

urlpatterns = router.urls
