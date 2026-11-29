from rest_framework import serializers

from audio.serializers import AudioResourceSerializer
from saudi_arabic.serializers import ArabicExpressionSerializer
from vocabulary.serializers import VocabularySerializer

from .models import Course, Lesson, Module


class LessonListSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    is_own = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = [
            "id", "module", "slug", "title_bn", "title_ar", "title_en", "skill", "topic", "order",
            "estimated_minutes", "book_volume", "source_reference", "status", "is_own",
        ]

    def get_status(self, obj):
        return self.context.get("progress", {}).get(obj.id, "not_started")

    def get_is_own(self, obj):
        request = self.context.get("request")
        return bool(request and obj.created_by_id == request.user.id)


class LessonDetailSerializer(LessonListSerializer):
    vocabulary = VocabularySerializer(many=True, read_only=True)
    expressions = ArabicExpressionSerializer(many=True, read_only=True)
    audio = AudioResourceSerializer(many=True, read_only=True)
    exercises = serializers.SerializerMethodField()
    course = serializers.SerializerMethodField()
    neighbours = serializers.SerializerMethodField()

    class Meta(LessonListSerializer.Meta):
        fields = LessonListSerializer.Meta.fields + [
            "explanation_bn", "explanation_en", "vocabulary", "expressions", "audio", "exercises", "course",
            "neighbours",
        ]

    def get_exercises(self, obj):
        return [
            {"id": e.id, "title_bn": e.title_bn, "kind": e.kind, "question_count": e.questions.count()}
            for e in obj.exercises.all()
        ]

    def get_course(self, obj):
        c = obj.module.course
        return {"id": c.id, "slug": c.slug, "title_bn": c.title_bn, "track": c.track,
                "module_title_bn": obj.module.title_bn}

    def get_neighbours(self, obj):
        siblings = list(Lesson.objects.filter(module=obj.module, created_by__isnull=True, is_published=True)
                        .order_by("order", "id").values_list("id", flat=True))
        if obj.id not in siblings:
            return {"previous": None, "next": None}
        i = siblings.index(obj.id)
        return {"previous": siblings[i - 1] if i > 0 else None,
                "next": siblings[i + 1] if i + 1 < len(siblings) else None}


class LessonWriteSerializer(serializers.ModelSerializer):
    """Learners use this to add their own textbook lesson references."""

    class Meta:
        model = Lesson
        fields = [
            "id", "module", "title_bn", "title_ar", "title_en", "skill", "topic", "order", "estimated_minutes",
            "explanation_bn", "book_volume", "source_reference",
        ]

    def validate(self, attrs):
        request = self.context["request"]
        module = attrs.get("module") or getattr(self.instance, "module", None)
        if not request.user.is_staff and module and module.course.track not in ("madinah", "bayna_yadayk"):
            raise serializers.ValidationError("শুধু মদিনা ও বাইনা ইয়াদাইক কোর্সে নিজের পাঠ যোগ করা যায়।")
        if not request.user.is_staff and not attrs.get("source_reference", getattr(self.instance, "source_reference", "")):
            raise serializers.ValidationError({"source_reference": "বইয়ের রেফারেন্স লিখুন (যেমন: বই ১, পাঠ ৩)।"})
        return attrs


class ModuleSerializer(serializers.ModelSerializer):
    lessons = serializers.SerializerMethodField()

    class Meta:
        model = Module
        fields = ["id", "course", "slug", "title_bn", "title_ar", "title_en", "description_bn", "order", "lessons"]

    def get_lessons(self, obj):
        visible = self.context.get("visible_lessons")
        lessons = [lsn for lsn in obj.lessons.all() if visible is None or visible(lsn)]
        return LessonListSerializer(lessons, many=True, context=self.context).data


class CourseListSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, default=0)
    completed_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Course
        fields = [
            "id", "track", "slug", "book", "title_bn", "title_ar", "title_en", "description_bn", "level", "order",
            "lesson_count", "completed_count",
        ]


class CourseDetailSerializer(CourseListSerializer):
    modules = ModuleSerializer(many=True, read_only=True)

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["modules"]
