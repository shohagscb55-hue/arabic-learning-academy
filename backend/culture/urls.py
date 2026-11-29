from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("culture/topics", views.CulturalTopicViewSet, basename="culture")

urlpatterns = router.urls
