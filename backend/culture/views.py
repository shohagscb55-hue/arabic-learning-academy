from rest_framework import viewsets

from core.permissions import IsAdminOrReadOnly

from .models import CulturalTopic
from .serializers import CulturalTopicSerializer


class CulturalTopicViewSet(viewsets.ModelViewSet):
    queryset = CulturalTopic.objects.prefetch_related("key_phrases__audio")
    serializer_class = CulturalTopicSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["kind", "category"]
    search_fields = ["title_bn", "title_en", "body_bn"]
    lookup_field = "slug"
    pagination_class = None
