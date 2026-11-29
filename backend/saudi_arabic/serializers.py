from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema_field, inline_serializer
from rest_framework import serializers

from audio.serializers import AudioResourceSerializer

from .models import ArabicExpression, Dialogue, DialogueLine, ExpressionTranslation, variant_problems


def variants_prefetch(prefix: str = ""):
    """Prefetch for the `variants` field (published regional forms only)."""
    return Prefetch(f"{prefix}variants", queryset=ArabicExpression.objects.filter(status="published")
                    .prefetch_related("audio").order_by("region", "id"))


class ExpressionTranslationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpressionTranslation
        fields = ["language", "meaning", "pronunciation", "example", "example_pronunciation", "usage_note"]


class ArabicExpressionSerializer(serializers.ModelSerializer):
    audio = AudioResourceSerializer(many=True, read_only=True)
    translations = ExpressionTranslationSerializer(many=True, read_only=True)
    situation_label = serializers.CharField(source="get_situation_display", read_only=True)
    register_label = serializers.CharField(source="get_register_display", read_only=True)
    region_label = serializers.CharField(source="get_region_display", read_only=True)
    variants = serializers.SerializerMethodField()

    class Meta:
        model = ArabicExpression
        fields = [
            "id", "lesson", "situation", "situation_label", "register", "register_label", "region", "region_label",
            "arabic", "pronunciation_bn", "meaning_bn", "meaning_en", "example_arabic", "example_pronunciation_bn",
            "example_bn", "fusha_equivalent", "saudi_equivalent", "usage_note_bn", "level", "order", "audio",
            "translations", "variant_of", "variants",
        ]

    @extend_schema_field(inline_serializer("ExpressionVariant", {
        "id": serializers.IntegerField(), "arabic": serializers.CharField(),
        "pronunciation_bn": serializers.CharField(), "region": serializers.CharField(),
        "region_label": serializers.CharField(), "audio": AudioResourceSerializer(many=True)}, many=True))
    def get_variants(self, obj) -> list[dict]:
        """Published regional forms of this phrase (only on main phrases)."""
        return [{"id": v.id, "arabic": v.arabic, "pronunciation_bn": v.pronunciation_bn, "region": v.region,
                 "region_label": v.get_region_display(),
                 "audio": AudioResourceSerializer(v.audio.all(), many=True).data}
                for v in obj.variants.all() if v.status == "published" and v.deleted_at is None]

    def validate(self, attrs):
        fusha = attrs.get("fusha_equivalent", getattr(self.instance, "fusha_equivalent", ""))
        saudi = attrs.get("saudi_equivalent", getattr(self.instance, "saudi_equivalent", ""))
        if not (fusha or saudi):
            raise serializers.ValidationError("ফুসহা অথবা সৌদি সমতুল্য রূপ দিতে হবে।")
        base = attrs.get("variant_of", getattr(self.instance, "variant_of", None))
        problems = variant_problems(
            base, situation=attrs.get("situation", getattr(self.instance, "situation", "")),
            region=attrs.get("region", getattr(self.instance, "region", "general")),
            pk=getattr(self.instance, "pk", None))
        if problems:
            raise serializers.ValidationError(problems)
        return attrs


class DialogueLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = DialogueLine
        fields = ["id", "order", "speaker_bn", "arabic", "pronunciation_bn", "meaning_bn", "meaning_en"]


class DialogueSerializer(serializers.ModelSerializer):
    lines = DialogueLineSerializer(many=True, read_only=True)
    region_label = serializers.CharField(source="get_region_display", read_only=True)

    class Meta:
        model = Dialogue
        fields = ["id", "lesson", "slug", "title_bn", "title_ar", "situation", "register", "region", "region_label",
                  "level", "order", "lines"]
