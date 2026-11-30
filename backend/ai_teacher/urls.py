from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("ai/conversations", views.AIConversationViewSet, basename="ai-conversation")

urlpatterns = [
    path("ai/status/", views.AIStatusView.as_view(), name="ai-status"),
    path("ai/usage/", views.AIUsageView.as_view(), name="ai-usage"),
    path("admin/ai-usage/", views.AIUsageReportView.as_view(), name="ai-usage-report"),
] + router.urls
