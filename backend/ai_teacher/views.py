from django.conf import settings
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.throttles import AIRateThrottle

from .models import AIConversation
from .providers import AIProviderError
from .serializers import (
    AIConversationDetailSerializer, AIConversationSerializer, AIMessageSerializer, SendMessageSerializer,
)
from .services import send_message


class AIConversationViewSet(viewsets.ModelViewSet):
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
            return Response({"detail": "AI provider error", "message_bn": exc.message_bn, "retryable": exc.retryable},
                            status=exc.status)
        return Response(AIMessageSerializer(reply).data)


class AIStatusView(APIView):
    def get(self, request):
        return Response({"provider": settings.AI_PROVIDER, "is_live": settings.AI_PROVIDER != "mock",
                         "model": settings.AI_MODEL if settings.AI_PROVIDER != "mock" else None})
