from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("courses", views.CourseViewSet, basename="course")
router.register("units", views.UnitViewSet, basename="unit")
router.register("chapters", views.ChapterViewSet, basename="chapter")
router.register("lessons", views.LessonViewSet, basename="lesson")
router.register("lesson-blocks", views.LessonBlockViewSet, basename="lesson-block")

urlpatterns = router.urls

from django.urls import path  # noqa: E402

from . import public  # noqa: E402

urlpatterns += [
    path("public/courses/", public.PublicCourseList.as_view(), name="public-course-list"),
    path("public/courses/<slug:slug>/", public.PublicCourseDetail.as_view(), name="public-course-detail"),
    path("public/lessons/<int:pk>/", public.PublicLessonDetail.as_view(), name="public-lesson-detail"),
]
