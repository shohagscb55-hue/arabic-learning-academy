from rest_framework import serializers

from .models import AudioResource


class AudioResourceSerializer(serializers.ModelSerializer):
    # Relative URL (/media/audio/...) so it works through the frontend domain, not the API host.
    file = serializers.SerializerMethodField()

    def get_file(self, obj):
        return obj.file.url if obj.file else ""

    class Meta:
        model = AudioResource
        fields = ["id", "file", "speaker", "dialect", "license_note"]
