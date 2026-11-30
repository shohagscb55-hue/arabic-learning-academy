from django.conf import settings
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_response
from core.permissions import IsAdminRole

from . import usage
from core.throttles import AIRateThrottle

from .models import AIConversation
from .providers import AIProviderError
from .serializers import (
    AIConversationDetailSerializer, AIConversationSerializer, AIMessageSerializer, SendMessageSerializer,
)
from .services import send_message
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import serializers as drf_serializers

from core.schema import errors
from .serializers import SendMessageSerializer


@extend_schema_view(
    send=extend_schema(request=SendMessageSerializer, responses={200: AIMessageSerializer, **errors(400, 429, 502, 503)}),
)
@extend_schema(tags=["ai"])
class AIConversationViewSet(viewsets.ModelViewSet):
    queryset = AIConversation.objects.none()  # for schema generation; get_queryset() scopes per user
    filterset_fields = ["mode"]

    def get_queryset(self):
        qs = AIConversation.objects.filter(user=self.request.user).select_related("lesson")
        return qs.prefetch_related("messages") if self.action == "retrieve" else qs

    def get_serializer_class(self):
        return AIConversationDetailSerializer if self.action == "retrieve" else AIConversationSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"], throttle_classes=[AIRateThrottle])
    def send(self, request, pk=None):
        conversation = self.get_object()
        ser = SendMessageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            reply = send_message(request.user, conversation, ser.validated_data["content"],
                                 ser.validated_data["input_mode"])
        except AIProviderError as exc:
            return error_response(exc.code, exc.status, message_bn=exc.message_bn, retryable=exc.retryable)
        return Response(AIMessageSerializer(reply).data)


@extend_schema(tags=["ai"], responses={200: inline_serializer("AIUsageToday", {
    "tier": drf_serializers.ChoiceField(choices=["free", "premium"]), "messages_today": drf_serializers.IntegerField(),
    "message_limit": drf_serializers.IntegerField(), "messages_left": drf_serializers.IntegerField(),
    "cost_today_usd": drf_serializers.CharField(), "cost_limit_usd": drf_serializers.CharField()})})
class AIUsageView(APIView):
    """The learner's AI allowance for today."""

    def get(self, request):
        return Response(usage.quota_status(request.user).as_dict())


@extend_schema(tags=["admin"], responses={200: inline_serializer("AIUsageReport", {
    "month_cost_usd": drf_serializers.CharField(), "month_budget_usd": drf_serializers.CharField(),
    "days": inline_serializer("AIUsageDay", {
        "date": drf_serializers.DateField(), "calls": drf_serializers.IntegerField(),
        "learners": drf_serializers.IntegerField(), "errors": drf_serializers.IntegerField(),
        "fallbacks": drf_serializers.IntegerField(), "input_tokens": drf_serializers.IntegerField(),
        "output_tokens": drf_serializers.IntegerField(), "cache_read_tokens": drf_serializers.IntegerField(),
        "cost_usd": drf_serializers.CharField()}, many=True)})})
class AIUsageReportView(APIView):
    """Daily AI calls, tokens and estimated cost for the whole site (admins only)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        try:
            days = max(1, min(90, int(request.query_params.get("days", 30))))
        except ValueError:
            days = 30
        q = usage.quota_status(request.user)
        return Response({"month_cost_usd": str(q.month_cost), "month_budget_usd": str(q.month_budget),
                         "days": usage.daily_report(days)})


@extend_schema(tags=["ai"], responses={200: inline_serializer("AIStatus", {
    "provider": drf_serializers.CharField(), "is_live": drf_serializers.BooleanField(),
    "model": drf_serializers.CharField(allow_null=True)})})
class AIStatusView(APIView):
    def get(self, request):
        return Response({"provider": settings.AI_PROVIDER, "is_live": settings.AI_PROVIDER != "mock",
                         "model": settings.AI_MODEL if settings.AI_PROVIDER != "mock" else None})
