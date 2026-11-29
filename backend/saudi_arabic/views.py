from rest_framework import viewsets

from core.permissions import IsAdminOrReadOnly

from .models import ArabicExpression
from .serializers import ArabicExpressionSerializer


class ArabicExpressionViewSet(viewsets.ModelViewSet):
    queryset = ArabicExpression.objects.prefetch_related("audio")
    serializer_class = ArabicExpressionSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["situation", "register", "level", "lesson"]
    search_fields = ["arabic", "meaning_bn", "meaning_en", "pronunciation_bn", "fusha_equivalent", "saudi_equivalent"]
