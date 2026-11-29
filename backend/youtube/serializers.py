from rest_framework import serializers

from .models import VideoProgress, VideoResource, VideoWord, extract_youtube_id


class VideoResourceSerializer(serializers.ModelSerializer):
    url = serializers.CharField(read_only=True)
    video_url = serializers.CharField(write_only=True, required=False, help_text="YouTube URL or id.")
    watched = serializers.SerializerMethodField()
    favorite = serializers.SerializerMethodField()
    is_own = serializers.SerializerMethodField()
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = VideoResource
        fields = [
            "id", "youtube_id", "video_url", "url", "title", "channel", "level", "category", "category_label",
            "topic", "thumbnail_url", "notes_bn", "transcript", "watched", "favorite", "is_own", "created_at",
        ]
        read_only_fields = ["youtube_id", "created_at"]
        extra_kwargs = {"transcript": {"required": False}}

    def _progress(self, obj):
        return self.context.get("progress", {}).get(obj.id)

    def get_watched(self, obj) -> bool:
        p = self._progress(obj)
        return bool(p and p.watched)

    def get_favorite(self, obj) -> bool:
        p = self._progress(obj)
        return bool(p and p.favorite)

    def get_is_own(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and obj.added_by_id == request.user.id)

    def validate(self, attrs):
        raw = attrs.pop("video_url", None)
        if raw is not None:
            vid = extract_youtube_id(raw)
            if not vid:
                raise serializers.ValidationError({"video_url": "সঠিক YouTube লিংক দিন।"})
            attrs["youtube_id"] = vid
        elif not self.instance:
            raise serializers.ValidationError({"video_url": "YouTube লিংক দিতে হবে।"})
        return attrs


class VideoWordSerializer(serializers.ModelSerializer):
    class Meta:
        model = VideoWord
        fields = ["id", "video", "arabic", "pronunciation_bn", "meaning_bn", "created_at"]
        read_only_fields = ["created_at"]


class VideoProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = VideoProgress
        fields = ["watched", "favorite", "watched_at"]
        read_only_fields = ["watched_at"]
