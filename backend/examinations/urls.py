from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("exercises/questions", views.QuestionViewSet, basename="question")
router.register("exercises", views.ExerciseViewSet, basename="exercise")
router.register("exams/attempts", views.ExamAttemptViewSet, basename="attempt")
router.register("exams", views.ExamViewSet, basename="exam")

from django.urls import path  # noqa: E402

urlpatterns = [path("revision/", views.RevisionView.as_view(), name="revision"), *router.urls]
