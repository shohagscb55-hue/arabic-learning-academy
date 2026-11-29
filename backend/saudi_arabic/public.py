"""Public (no login) Saudi phrasebook."""
from drf_spectacular.utils import extend_schema
from rest_framework import generics

from core.models import PublishStatus
from core.public import PublicAPIMixin

from .models import ArabicExpression
from .serializers import ArabicExpressionSerializer, variants_prefetch


@extend_schema(tags=["public"])
class PublicExpressionList(PublicAPIMixin, generics.ListAPIView):
    """All published Saudi expressions, ordered by situation (no login). Small fixed set, not paginated."""

    serializer_class = ArabicExpressionSerializer
    pagination_class = None
    filterset_fields = ["situation", "register", "region", "level"]

    def get_queryset(self):
        return ArabicExpression.objects.filter(status=PublishStatus.PUBLISHED).prefetch_related("audio", "translations", variants_prefetch())
