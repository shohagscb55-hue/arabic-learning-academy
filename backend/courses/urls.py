from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("curriculum/courses", views.CourseViewSet, basename="course")
router.register("curriculum/modules", views.ModuleViewSet, basename="module")
router.register("curriculum/lessons", views.LessonViewSet, basename="lesson")

urlpatterns = router.urls
