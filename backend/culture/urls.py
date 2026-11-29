from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("culture/topics", views.CulturalTopicViewSet, basename="culture")

urlpatterns = router.urls

from django.urls import path  # noqa: E402

from . import public  # noqa: E402

urlpatterns += [
    path("public/culture/topics/", public.PublicCultureList.as_view(), name="public-culture-list"),
    path("public/culture/topics/<slug:slug>/", public.PublicCultureDetail.as_view(), name="public-culture-detail"),
]
