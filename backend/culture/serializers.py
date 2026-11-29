from rest_framework import serializers

from saudi_arabic.serializers import ArabicExpressionSerializer

from .models import CulturalTopic


class CulturalTopicSerializer(serializers.ModelSerializer):
    key_phrases = ArabicExpressionSerializer(many=True, read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = CulturalTopic
        fields = [
            "id", "slug", "kind", "kind_label", "category", "category_label", "title_bn", "title_ar", "title_en",
            "body_bn", "key_phrases", "source_name", "source_url", "source_checked_on", "is_verified", "order",
        ]
