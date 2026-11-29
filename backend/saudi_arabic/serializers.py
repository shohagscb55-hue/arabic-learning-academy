from rest_framework import serializers

from audio.serializers import AudioResourceSerializer

from .models import ArabicExpression, Dialogue, DialogueLine, ExpressionTranslation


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

    class Meta:
        model = ArabicExpression
        fields = [
            "id", "lesson", "situation", "situation_label", "register", "register_label", "region", "region_label",
            "arabic", "pronunciation_bn", "meaning_bn", "meaning_en", "example_arabic", "example_pronunciation_bn",
            "example_bn", "fusha_equivalent", "saudi_equivalent", "usage_note_bn", "level", "order", "audio",
            "translations",
        ]

    def validate(self, attrs):
        fusha = attrs.get("fusha_equivalent", getattr(self.instance, "fusha_equivalent", ""))
        saudi = attrs.get("saudi_equivalent", getattr(self.instance, "saudi_equivalent", ""))
        if not (fusha or saudi):
            raise serializers.ValidationError("ফুসহা অথবা সৌদি সমতুল্য রূপ দিতে হবে।")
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
