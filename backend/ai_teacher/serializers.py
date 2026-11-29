from rest_framework import serializers

from .models import AIConversation, AIMessage


class AIMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIMessage
        fields = ["id", "role", "content", "input_mode", "created_at"]


class AIConversationSerializer(serializers.ModelSerializer):
    lesson_title_bn = serializers.CharField(source="lesson.title_bn", read_only=True, default=None)
    mode_label = serializers.CharField(source="get_mode_display", read_only=True)

    class Meta:
        model = AIConversation
        fields = ["id", "title", "mode", "mode_label", "scenario", "lesson", "lesson_title_bn", "created_at",
                  "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        mode = attrs.get("mode", getattr(self.instance, "mode", "free"))
        if mode == "roleplay" and not attrs.get("scenario", getattr(self.instance, "scenario", "")):
            raise serializers.ValidationError({"scenario": "কথোপকথনের পরিস্থিতি বেছে নিন।"})
        if mode == "lesson" and not attrs.get("lesson", getattr(self.instance, "lesson", None)):
            raise serializers.ValidationError({"lesson": "কোন পাঠ শিখতে চান বেছে নিন।"})
        lesson = attrs.get("lesson")
        if lesson:
            from courses.selectors import visible_lessons_q
            user = self.context["request"].user
            if not type(lesson).objects.filter(visible_lessons_q(user), pk=lesson.pk).exists():
                raise serializers.ValidationError({"lesson": "পাঠটি পাওয়া যায়নি।"})
        return attrs


class AIConversationDetailSerializer(AIConversationSerializer):
    messages = AIMessageSerializer(many=True, read_only=True)

    class Meta(AIConversationSerializer.Meta):
        fields = AIConversationSerializer.Meta.fields + ["messages"]


class SendMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=4000, trim_whitespace=True)
    input_mode = serializers.ChoiceField(choices=["text", "speech"], default="text")
