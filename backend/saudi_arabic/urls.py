from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("saudi/expressions", views.ArabicExpressionViewSet, basename="expression")
router.register("saudi/dialogues", views.DialogueViewSet, basename="dialogue")

urlpatterns = router.urls

from django.urls import path  # noqa: E402

from . import public  # noqa: E402

urlpatterns += [path("public/saudi/expressions/", public.PublicExpressionList.as_view(), name="public-expressions")]
