from rest_framework import serializers

from audio.serializers import AudioResourceSerializer

from .models import ArabicExpression


class ArabicExpressionSerializer(serializers.ModelSerializer):
    audio = AudioResourceSerializer(many=True, read_only=True)
    situation_label = serializers.CharField(source="get_situation_display", read_only=True)
    register_label = serializers.CharField(source="get_register_display", read_only=True)

    class Meta:
        model = ArabicExpression
        fields = [
            "id", "lesson", "situation", "situation_label", "register", "register_label", "arabic",
            "pronunciation_bn", "meaning_bn", "meaning_en", "example_arabic", "example_pronunciation_bn",
            "example_bn", "fusha_equivalent", "saudi_equivalent", "usage_note_bn", "level", "order", "audio",
        ]

    def validate(self, attrs):
        fusha = attrs.get("fusha_equivalent", getattr(self.instance, "fusha_equivalent", ""))
        saudi = attrs.get("saudi_equivalent", getattr(self.instance, "saudi_equivalent", ""))
        if not (fusha or saudi):
            raise serializers.ValidationError("ফুসহা অথবা সৌদি সমতুল্য রূপ দিতে হবে।")
        return attrs
