from rest_framework import serializers

from audio.serializers import AudioResourceSerializer

from .models import SavedWord, Vocabulary, VocabularyTranslation


class VocabularyTranslationSerializer(serializers.ModelSerializer):
    class Meta:
        model = VocabularyTranslation
        fields = ["language", "meaning", "pronunciation", "example"]


class VocabularySerializer(serializers.ModelSerializer):
    audio = AudioResourceSerializer(many=True, read_only=True)
    translations = VocabularyTranslationSerializer(many=True, read_only=True)
    is_saved = serializers.SerializerMethodField()

    class Meta:
        model = Vocabulary
        fields = [
            "id", "lesson", "arabic", "arabic_plain", "pronunciation_bn", "meaning_bn", "meaning_en",
            "part_of_speech", "gender", "plural_arabic", "root", "register", "example_arabic", "example_bn",
            "topic", "level", "order", "audio", "translations", "is_saved",
        ]
        read_only_fields = ["arabic_plain"]

    def get_is_saved(self, obj) -> bool:
        saved = self.context.get("saved_ids")
        return obj.id in saved if saved is not None else False


class SavedWordSerializer(serializers.ModelSerializer):
    vocabulary_detail = VocabularySerializer(source="vocabulary", read_only=True)
    is_mastered = serializers.BooleanField(read_only=True)

    class Meta:
        model = SavedWord
        fields = ["id", "vocabulary", "vocabulary_detail", "box", "due_date", "correct_count", "wrong_count",
                  "last_reviewed_at", "personal_note_bn", "is_mastered", "created_at"]
        read_only_fields = ["box", "due_date", "correct_count", "wrong_count", "last_reviewed_at", "created_at"]


class ReviewSerializer(serializers.Serializer):
    correct = serializers.BooleanField()
