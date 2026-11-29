from rest_framework import viewsets

from core.models import PublishStatus
from core.permissions import IsAdminOrReadOnly

from .models import ArabicExpression, Dialogue
from .serializers import ArabicExpressionSerializer, DialogueSerializer, variants_prefetch


class PublishedForLearnersMixin:
    """Learners only see published rows; content roles also see drafts and items in review."""

    def scope(self, qs):
        if self.request.user.can_manage_content:
            return qs
        return qs.filter(status=PublishStatus.PUBLISHED)


class ArabicExpressionViewSet(PublishedForLearnersMixin, viewsets.ModelViewSet):
    queryset = ArabicExpression.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = ArabicExpressionSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["situation", "register", "region", "level", "lesson", "variant_of"]
    search_fields = ["arabic", "meaning_bn", "meaning_en", "pronunciation_bn", "fusha_equivalent", "saudi_equivalent"]

    def get_queryset(self):
        return self.scope(ArabicExpression.objects.prefetch_related("audio", "translations", variants_prefetch()))

    def perform_destroy(self, instance):
        instance.soft_delete()


class DialogueViewSet(PublishedForLearnersMixin, viewsets.ModelViewSet):
    queryset = Dialogue.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = DialogueSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["lesson", "situation", "register", "region", "level"]
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        return self.scope(Dialogue.objects.prefetch_related("lines"))

    def perform_destroy(self, instance):
        instance.soft_delete()
