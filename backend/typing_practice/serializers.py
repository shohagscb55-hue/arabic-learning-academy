from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import ArabicLetter, TypingLesson, TypingProgress, TypingSession

MAX_DURATION = 3 * 60 * 60  # one session: at most three hours
MAX_CHARS = 50_000
MAX_CPM = 900  # faster than any human typist: the request is rejected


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


class TypingProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypingProgress
        fields = ["lesson", "completed", "best_speed", "best_accuracy", "attempts", "last_practiced_at"]
        extra_kwargs = {"best_speed": {"help_text": "Best words per minute (5 characters = 1 word)"}}


class TypingLessonSerializer(serializers.ModelSerializer):
    level_label = serializers.CharField(source="get_level_display", read_only=True)
    audio_url = serializers.SerializerMethodField(help_text="The target text read by the server voice (Fusha)")
    progress = serializers.SerializerMethodField()

    class Meta:
        model = TypingLesson
        fields = ["id", "level", "level_label", "order", "title_bn", "target_text", "bengali_pronunciation",
                  "bengali_meaning", "instructions_bn", "strict", "audio_url", "progress"]

    def get_audio_url(self, obj) -> str | None:
        return obj.audio_file.url if obj.audio_file else None

    @extend_schema_field(TypingProgressSerializer(allow_null=True))
    def get_progress(self, obj):
        p = self.context.get("progress", {}).get(obj.id)
        return TypingProgressSerializer(p).data if p else None


class LetterTallySerializer(serializers.Serializer):
    attempts = serializers.IntegerField(min_value=0, max_value=MAX_CHARS)
    mistakes = serializers.IntegerField(min_value=0, max_value=MAX_CHARS)
    typed_instead = serializers.DictField(child=serializers.IntegerField(min_value=1, max_value=MAX_CHARS),
                                          required=False, help_text="{character typed by mistake: count}")


class TypingSessionCreateSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=TypingSession.Mode.choices)
    lesson = serializers.PrimaryKeyRelatedField(queryset=TypingLesson.objects.filter(is_active=True), required=False,
                                                allow_null=True)
    started_at = serializers.DateTimeField(required=False, allow_null=True)
    duration_seconds = serializers.IntegerField(min_value=1, max_value=MAX_DURATION)
    total_characters = serializers.IntegerField(min_value=0, max_value=MAX_CHARS)
    correct_characters = serializers.IntegerField(min_value=0, max_value=MAX_CHARS)
    incorrect_characters = serializers.IntegerField(min_value=0, max_value=MAX_CHARS)
    finished = serializers.BooleanField(default=False)
    test_minutes = serializers.IntegerField(min_value=1, max_value=10, required=False, allow_null=True)
    letters = serializers.DictField(
        child=LetterTallySerializer(), required=False,
        help_text="Lessons and tests: per expected letter, how often it was typed and how often wrongly")

    def validate_letters(self, value):
        known = set(ArabicLetter.objects.exclude(kind=ArabicLetter.Kind.DIACRITIC).values_list("character", flat=True))
        if len(value) > 60:
            raise serializers.ValidationError("Too many letters.")
        for char, tally in value.items():
            if char not in known:
                raise serializers.ValidationError(f"Unknown letter: {char!r}")
            if tally["mistakes"] > tally["attempts"]:
                raise serializers.ValidationError(f"{char}: more mistakes than attempts.")
            instead = tally.get("typed_instead") or {}
            if len(instead) > 20 or any(len(k) > 4 for k in instead):
                raise serializers.ValidationError(f"{char}: bad typed_instead.")
        return value

    def validate(self, data):
        if data["mode"] == TypingSession.Mode.LESSON and not data.get("lesson"):
            raise serializers.ValidationError({"lesson": "A lesson session needs a lesson."})
        if data["mode"] == TypingSession.Mode.TEST:
            if not data.get("test_minutes"):
                raise serializers.ValidationError({"test_minutes": "A timed test needs its length in minutes."})
            if data["duration_seconds"] > data["test_minutes"] * 60 + 10:
                raise serializers.ValidationError({"duration_seconds": "Longer than the test."})
            data["lesson"] = None
        if data["mode"] == TypingSession.Mode.FREE:
            data.pop("letters", None)  # free typing has no target, so there is nothing to judge
        if data["correct_characters"] > data["total_characters"]:
            raise serializers.ValidationError({"correct_characters": "Cannot exceed total_characters."})
        if data["correct_characters"] / (data["duration_seconds"] / 60) > MAX_CPM:
            raise serializers.ValidationError({"duration_seconds": "This speed is not humanly possible."})
        return data


class TypingSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypingSession
        fields = ["id", "mode", "lesson", "started_at", "completed_at", "duration_seconds", "total_characters",
                  "correct_characters", "incorrect_characters", "words_per_minute", "characters_per_minute",
                  "accuracy", "finished", "test_minutes"]
        extra_kwargs = {"words_per_minute": {"help_text": "(correct characters ÷ 5) per minute"}}


class TypingDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    minutes = serializers.IntegerField()
    sessions = serializers.IntegerField()
    best_wpm = serializers.DecimalField(max_digits=6, decimal_places=1, allow_null=True,
                                        help_text="Best words per minute that day (lessons and tests)")
    accuracy = serializers.DecimalField(max_digits=5, decimal_places=1, allow_null=True, help_text="Average that day")


class TypingLevelSerializer(serializers.Serializer):
    level = serializers.IntegerField()
    label = serializers.CharField()
    completed = serializers.IntegerField()
    total = serializers.IntegerField()


class DifficultLetterSerializer(serializers.Serializer):
    character = serializers.CharField()
    name_bn = serializers.CharField(help_text="Bengali name of the letter")
    attempts = serializers.IntegerField()
    mistakes = serializers.IntegerField()
    error_rate = serializers.DecimalField(max_digits=5, decimal_places=1, help_text="percent of attempts typed wrong")
    typed_instead = serializers.ListField(child=serializers.CharField(),
                                         help_text="What was typed most often instead, most common first")


class TypingStatsSerializer(serializers.Serializer):
    tests_taken = serializers.IntegerField()
    best_test_wpm = serializers.DecimalField(max_digits=6, decimal_places=1, allow_null=True,
                                             help_text="Best words per minute in a timed test (5 characters = 1 word)")
    best_test_accuracy = serializers.DecimalField(max_digits=5, decimal_places=1, allow_null=True)
    recent_test_wpm = serializers.DecimalField(max_digits=6, decimal_places=1, allow_null=True,
                                               help_text="Average of the last 10 tests")
    recent_test_accuracy = serializers.DecimalField(max_digits=5, decimal_places=1, allow_null=True)
    sessions = serializers.IntegerField(help_text="All saved practices: lessons, tests and free typing")
    practice_minutes = serializers.IntegerField()
    lessons_completed = serializers.IntegerField()
    lessons_total = serializers.IntegerField()
    recent_tests = TypingSessionSerializer(many=True, help_text="The last 10 tests, newest first")
    daily = TypingDaySerializer(many=True, help_text="The last 14 days, oldest first (days without practice are zero)")
    levels = TypingLevelSerializer(many=True)
    difficult_letters = DifficultLetterSerializer(
        many=True, help_text="Up to 5 letters with the highest error rate (at least 5 attempts and 2 mistakes)")
