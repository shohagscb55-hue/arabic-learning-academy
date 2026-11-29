from rest_framework import viewsets

from core.permissions import IsAdminOrReadOnly
from saudi_arabic.views import PublishedForLearnersMixin

from .models import CulturalTopic
from .serializers import CulturalTopicSerializer


class CulturalTopicViewSet(PublishedForLearnersMixin, viewsets.ModelViewSet):
    queryset = CulturalTopic.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = CulturalTopicSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["kind", "category"]
    search_fields = ["title_bn", "title_en", "body_bn"]
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        return self.scope(CulturalTopic.objects.prefetch_related("key_phrases__audio", "key_phrases__translations"))

    def perform_destroy(self, instance):
        instance.soft_delete()
