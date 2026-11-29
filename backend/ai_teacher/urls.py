from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("conversations", views.AIConversationViewSet, basename="ai-conversation")

urlpatterns = [path("status/", views.AIStatusView.as_view(), name="ai-status")] + router.urls
