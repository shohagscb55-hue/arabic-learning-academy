from django.db.models import Prefetch
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from core.audit import audit
from core.permissions import IsAdminOrReadOnly
from core.schema import errors
from saudi_arabic.models import ArabicExpression
from saudi_arabic.serializers import variants_prefetch
from saudi_arabic.views import PublishedForLearnersMixin

from .models import CulturalTopic
from .serializers import CulturalTopicSerializer, MarkCheckedSerializer


class CulturalTopicViewSet(PublishedForLearnersMixin, viewsets.ModelViewSet):
    queryset = CulturalTopic.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = CulturalTopicSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["kind", "category"]
    search_fields = ["title_bn", "title_en", "body_bn"]
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        phrases = ArabicExpression.objects.prefetch_related("audio", "translations", variants_prefetch())
        return self.scope(CulturalTopic.objects.prefetch_related(Prefetch("key_phrases", queryset=phrases)))

    @extend_schema(request=MarkCheckedSerializer, responses={200: CulturalTopicSerializer, **errors(400, 403)})
    @action(detail=True, methods=["post"], url_path="mark-checked")
    def mark_checked(self, request, slug=None):
        """Content roles record that the official source was checked (restarts the review interval)."""
        if not request.user.can_manage_content:
            raise PermissionDenied("শুধু কনটেন্ট টিম এটি করতে পারে।")
        topic = self.get_object()
        ser = MarkCheckedSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        before = {"source_checked_on": str(topic.source_checked_on), "source_url": topic.source_url}
        topic.source_checked_on = ser.validated_data.get("checked_on", timezone.localdate())
        topic.source_checked_by = request.user
        for field in ("source_url", "source_name"):
            if field in ser.validated_data:
                setattr(topic, field, ser.validated_data[field])
        if topic.kind == CulturalTopic.Kind.LEGAL and not topic.source_url:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"source_url": "আইনি বিষয়ের জন্য সরকারি সূত্রের লিংক দিন।"})
        topic.save()
        audit(request, "culture.source_checked", target=topic, before=before,
              after={"source_checked_on": str(topic.source_checked_on), "source_url": topic.source_url})
        return Response(CulturalTopicSerializer(topic, context=self.get_serializer_context()).data)

    def perform_destroy(self, instance):
        instance.soft_delete()
