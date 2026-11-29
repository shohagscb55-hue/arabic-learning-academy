from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("ai/conversations", views.AIConversationViewSet, basename="ai-conversation")

urlpatterns = [path("ai/status/", views.AIStatusView.as_view(), name="ai-status")] + router.urls
