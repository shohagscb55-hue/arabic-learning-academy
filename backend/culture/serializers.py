from rest_framework import serializers

from saudi_arabic.serializers import ArabicExpressionSerializer

from .models import CulturalTopic


class CulturalTopicSerializer(serializers.ModelSerializer):
    key_phrases = ArabicExpressionSerializer(many=True, read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    review_status = serializers.ChoiceField(choices=CulturalTopic.ReviewStatus.choices, read_only=True)
    review_due_on = serializers.DateField(read_only=True, allow_null=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = CulturalTopic
        fields = [
            "id", "slug", "kind", "kind_label", "category", "category_label", "title_bn", "title_ar", "title_en",
            "body_bn", "key_phrases", "source_name", "source_url", "source_checked_on", "is_verified",
            "review_status", "review_due_on", "review_interval_days", "order",
        ]


class MarkCheckedSerializer(serializers.Serializer):
    checked_on = serializers.DateField(required=False, help_text="Default: today. Cannot be in the future.")
    source_url = serializers.URLField(required=False)
    source_name = serializers.CharField(required=False, max_length=200)

    def validate_checked_on(self, value):
        from django.utils import timezone
        if value > timezone.localdate():
            raise serializers.ValidationError("ভবিষ্যতের তারিখ দেওয়া যাবে না।")
        return value

    def validate_source_url(self, value):
        if not value.startswith("https://"):
            raise serializers.ValidationError("সরকারি সূত্রের https লিংক দিন।")
        return value
