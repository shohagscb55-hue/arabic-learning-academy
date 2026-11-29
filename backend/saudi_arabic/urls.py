from rest_framework.routers import SimpleRouter

from . import views

# Paths kept identical to the previous API until the /api/v1/ milestone.
router = SimpleRouter()
router.register("curriculum/expressions", views.ArabicExpressionViewSet, basename="expression")
router.register("curriculum/dialogues", views.DialogueViewSet, basename="dialogue")

urlpatterns = router.urls
