from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("exercises", views.ExerciseViewSet, basename="exercise")
router.register("questions", views.QuestionViewSet, basename="question")
router.register("exams", views.ExamViewSet, basename="exam")
router.register("attempts", views.ExamAttemptViewSet, basename="attempt")

urlpatterns = router.urls
