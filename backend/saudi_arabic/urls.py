from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("saudi/expressions", views.ArabicExpressionViewSet, basename="expression")
router.register("saudi/dialogues", views.DialogueViewSet, basename="dialogue")

urlpatterns = router.urls
