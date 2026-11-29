"""Public (no login) culture pages."""
from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import generics, serializers

from core.models import PublishStatus
from core.public import PublicAPIMixin
from core.translation import CONTENT_LANGUAGES, pick
from courses.public import LANG_PARAM
from saudi_arabic.models import ArabicExpression
from saudi_arabic.serializers import ArabicExpressionSerializer, variants_prefetch

from .models import CulturalTopic


class PublicCultureTopicSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    is_verified = serializers.BooleanField(read_only=True)
    review_status = serializers.ChoiceField(choices=CulturalTopic.ReviewStatus.choices, read_only=True)
    available_languages = serializers.SerializerMethodField()

    class Meta:
        model = CulturalTopic
        fields = ["id", "slug", "kind", "category", "title", "title_ar", "is_verified", "review_status",
                  "available_languages", "updated_at"]

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=CONTENT_LANGUAGES)))
    def get_available_languages(self, obj) -> list[str]:
        """Languages the article body is written in (always Bengali)."""
        return sorted({"bn"} | {t.language for t in obj.translations.all() if t.body})

    def get_title(self, obj) -> str:
        t = pick(obj.translations.all(), self.context["lang"])
        return t.title if t else obj.title_bn


class PublicCultureTopicDetailSerializer(PublicCultureTopicSerializer):
    body = serializers.SerializerMethodField()
    body_language = serializers.SerializerMethodField()
    key_phrases = ArabicExpressionSerializer(many=True, read_only=True)

    class Meta(PublicCultureTopicSerializer.Meta):
        fields = PublicCultureTopicSerializer.Meta.fields + [
            "body", "body_language", "key_phrases", "source_name", "source_url", "source_checked_on",
            "review_due_on"]

    def _body(self, obj):
        lang = self.context["lang"]
        for t in obj.translations.all():
            if t.language == lang and t.body:
                return lang, t.body
        return "bn", obj.body_bn

    review_due_on = serializers.DateField(read_only=True, allow_null=True)

    def get_body(self, obj) -> str:
        return self._body(obj)[1]

    @extend_schema_field(serializers.ChoiceField(choices=CONTENT_LANGUAGES))
    def get_body_language(self, obj) -> str:
        return self._body(obj)[0]


@extend_schema(tags=["public"], parameters=[LANG_PARAM])
class PublicCultureList(PublicAPIMixin, generics.ListAPIView):
    """Published Saudi culture and legal topics (no login)."""

    serializer_class = PublicCultureTopicSerializer
    pagination_class = None

    def get_queryset(self):
        return CulturalTopic.objects.filter(status=PublishStatus.PUBLISHED).prefetch_related("translations")


@extend_schema(tags=["public"], parameters=[LANG_PARAM])
class PublicCultureDetail(PublicAPIMixin, generics.RetrieveAPIView):
    serializer_class = PublicCultureTopicDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return CulturalTopic.objects.filter(status=PublishStatus.PUBLISHED).prefetch_related("translations", Prefetch(
            "key_phrases", queryset=ArabicExpression.objects.filter(status=PublishStatus.PUBLISHED)
            .prefetch_related("audio", "translations", variants_prefetch())))
