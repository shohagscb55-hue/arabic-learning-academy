from rest_framework import serializers

from curriculum.serializers import VocabularySerializer

from .models import DailyGoal, LearningNote, LearningProgress, LearningStreak, SavedWord


class DailyGoalSerializer(serializers.ModelSerializer):
    percent = serializers.IntegerField(read_only=True)
    is_complete = serializers.BooleanField(read_only=True)
    total_target = serializers.IntegerField(read_only=True)
    total_done = serializers.FloatField(read_only=True)

    class Meta:
        model = DailyGoal
        fields = ["date", "targets", "minutes_done", "words_learned", "lessons_completed", "questions_answered",
                  "questions_correct", "percent", "is_complete", "total_target", "total_done"]
        read_only_fields = [f for f in fields if f != "targets"]

    def validate_targets(self, value):
        if not isinstance(value, dict) or set(value) - set(DailyGoal.CATEGORIES):
            raise serializers.ValidationError(f"Allowed keys: {', '.join(DailyGoal.CATEGORIES)}")
        for k, v in value.items():
            if not isinstance(v, int) or not 0 <= v <= 120:
                raise serializers.ValidationError(f"{k}: ০ থেকে ১২০ মিনিটের মধ্যে দিন।")
        return {**DailyGoal.DEFAULT_TARGETS, **value}


class ActivitySerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=DailyGoal.CATEGORIES)
    minutes = serializers.FloatField(min_value=0.1, max_value=120)


class StreakSerializer(serializers.ModelSerializer):
    is_alive = serializers.BooleanField(read_only=True)

    class Meta:
        model = LearningStreak
        fields = ["current", "longest", "last_active_date", "is_alive"]


class LearningProgressSerializer(serializers.ModelSerializer):
    lesson_title_bn = serializers.CharField(source="lesson.title_bn", read_only=True)
    course_slug = serializers.CharField(source="lesson.module.course.slug", read_only=True)

    class Meta:
        model = LearningProgress
        fields = ["id", "lesson", "lesson_title_bn", "course_slug", "status", "best_score_percent", "attempts",
                  "completed_at", "last_reviewed_at", "updated_at"]


class LessonStatusSerializer(serializers.Serializer):
    lesson = serializers.IntegerField()
    status = serializers.ChoiceField(choices=[LearningProgress.Status.IN_PROGRESS, LearningProgress.Status.COMPLETED])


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


class LearningNoteSerializer(serializers.ModelSerializer):
    lesson_title_bn = serializers.CharField(source="lesson.title_bn", read_only=True, default=None)
    video_title = serializers.CharField(source="video.title", read_only=True, default=None)

    class Meta:
        model = LearningNote
        fields = ["id", "title", "body", "lesson", "lesson_title_bn", "video", "video_title", "pinned",
                  "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        from django.db.models import Q

        from curriculum.views import visible_lessons_q
        user = self.context["request"].user
        lesson, video = attrs.get("lesson"), attrs.get("video")
        if lesson and not type(lesson).objects.filter(visible_lessons_q(user), pk=lesson.pk).exists():
            raise serializers.ValidationError({"lesson": "পাঠটি পাওয়া যায়নি।"})
        if video and not type(video).objects.filter(Q(added_by__isnull=True) | Q(added_by=user), pk=video.pk).exists():
            raise serializers.ValidationError({"video": "ভিডিওটি পাওয়া যায়নি।"})
        return attrs
