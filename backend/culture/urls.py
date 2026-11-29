from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("curriculum/culture", views.CulturalTopicViewSet, basename="culture")

urlpatterns = router.urls
