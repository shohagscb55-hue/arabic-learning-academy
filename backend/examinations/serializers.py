import random

from drf_spectacular.utils import extend_schema_field, inline_serializer
from rest_framework import serializers

from .models import Exam, ExamAttempt, Exercise, Question


class QuestionPublicSerializer(serializers.ModelSerializer):
    """What the learner sees. Never includes which option is correct or the accepted answers."""

    options = serializers.SerializerMethodField()
    tokens = serializers.SerializerMethodField()
    answer_mode = serializers.SerializerMethodField()
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Question
        fields = ["id", "kind", "kind_label", "prompt_bn", "arabic_text", "audio_text", "topic", "skill",
                  "difficulty", "points", "answer_mode", "options", "tokens"]

    @extend_schema_field(serializers.ChoiceField(choices=["choice", "text", "tokens"]))
    def get_answer_mode(self, obj) -> str:
        if obj.is_choice:
            return "choice"
        return "tokens" if obj.kind == Question.Kind.SENTENCE_BUILD else "text"

    @extend_schema_field(inline_serializer("QuestionOption", {"id": serializers.IntegerField(),
                                                              "text": serializers.CharField()}, many=True))
    def get_options(self, obj) -> list[dict]:
        if not obj.is_choice:
            return []
        opts = [{"id": a.id, "text": a.text} for a in obj.answers.all()]
        random.Random(obj.id).shuffle(opts)  # stable per question, so the order doesn't jump on reload
        return opts

    def get_tokens(self, obj) -> list[str]:
        if obj.kind != Question.Kind.SENTENCE_BUILD:
            return []
        correct = next((a for a in obj.answers.all() if a.is_correct), None)
        if not correct:
            return []
        words = correct.text.split()
        rnd = random.Random(obj.id)
        for _ in range(5):
            rnd.shuffle(words)
            if words != correct.text.split() or len(words) < 2:
                break
        return words


class ExerciseSerializer(serializers.ModelSerializer):
    questions = QuestionPublicSerializer(many=True, read_only=True)
    question_count = serializers.IntegerField(source="questions.count", read_only=True)

    class Meta:
        model = Exercise
        fields = ["id", "lesson", "title_bn", "instructions_bn", "kind", "order", "question_count", "questions"]


class CheckAnswerSerializer(serializers.Serializer):
    response_text = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")
    answer_id = serializers.IntegerField(required=False, allow_null=True, default=None)


class ExamAnswerSerializer(CheckAnswerSerializer):
    question = serializers.IntegerField()


class SubmitExamSerializer(serializers.Serializer):
    answers = ExamAnswerSerializer(many=True)


class ExamListSerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(read_only=True)
    best_percent = serializers.SerializerMethodField()
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Exam
        fields = ["id", "title_bn", "description_bn", "kind", "kind_label", "time_limit_minutes", "pass_percent",
                  "week_start", "question_count", "best_percent", "created_at"]

    def get_best_percent(self, obj) -> int | None:
        return self.context.get("best", {}).get(obj.id)


class ExamDetailSerializer(ExamListSerializer):
    questions = QuestionPublicSerializer(many=True, read_only=True)

    class Meta(ExamListSerializer.Meta):
        fields = ExamListSerializer.Meta.fields + ["questions"]


class ExamAttemptSerializer(serializers.ModelSerializer):
    percent = serializers.IntegerField(read_only=True)
    passed = serializers.BooleanField(read_only=True)
    exam_title_bn = serializers.CharField(source="exam.title_bn", read_only=True)

    class Meta:
        model = ExamAttempt
        fields = ["id", "exam", "exam_title_bn", "created_at", "submitted_at", "score", "max_score", "percent",
                  "passed"]


class RevisionItemSerializer(serializers.Serializer):
    box = serializers.IntegerField(help_text="Leitner box 1-5 (1 = just missed)")
    lapses = serializers.IntegerField(help_text="How often this question was answered wrong")
    question = QuestionPublicSerializer()


class WeakTopicSerializer(serializers.Serializer):
    topic = serializers.CharField()
    answered = serializers.IntegerField()
    accuracy = serializers.IntegerField()


class RevisionSerializer(serializers.Serializer):
    due_questions = serializers.IntegerField()
    due_words = serializers.IntegerField(help_text="Saved words due for review (vocabulary/saved/due/)")
    in_revision = serializers.IntegerField()
    mastered = serializers.IntegerField()
    next_due_date = serializers.DateField(allow_null=True)
    questions = RevisionItemSerializer(many=True)
    weak_topics = WeakTopicSerializer(many=True)
