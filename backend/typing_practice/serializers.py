from rest_framework import serializers

from .models import ArabicLetter


class ArabicLetterSerializer(serializers.ModelSerializer):
    audio_url = serializers.SerializerMethodField(help_text="The letter's name")
    syllables_audio_url = serializers.SerializerMethodField(help_text="The letter with fatha, kasra, damma")
    example_audio_url = serializers.SerializerMethodField()

    class Meta:
        model = ArabicLetter
        fields = ["character", "kind", "order", "letter_name_ar", "bengali_pronunciation", "transliteration",
                  "sound_bn", "sound_note_bn", "is_difficult", "syllables_text", "example_ar", "example_bn",
                  "example_meaning_bn", "audio_url", "syllables_audio_url", "example_audio_url", "audio_source"]

    @staticmethod
    def _url(f) -> str | None:
        return f.url if f else None

    def get_audio_url(self, obj) -> str | None:
        return self._url(obj.audio_file)

    def get_syllables_audio_url(self, obj) -> str | None:
        return self._url(obj.syllables_audio_file)

    def get_example_audio_url(self, obj) -> str | None:
        return self._url(obj.example_audio_file)
