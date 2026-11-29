from drf_spectacular.utils import extend_schema_field, inline_serializer
from rest_framework import serializers

from audio.serializers import AudioResourceSerializer
from core.translation import CONTENT_LANGUAGES, pick, requested_language
from progress.models import LearningProgress
from saudi_arabic.serializers import ArabicExpressionSerializer, DialogueSerializer
from vocabulary.serializers import VocabularySerializer

from .blocks import LessonBlockSerializer, lesson_languages
from .models import Chapter, Course, Lesson, Unit


class LocalizedMixin:
    """Adds the translation for the requested language (falls back to Bengali)."""

    def _translation(self, obj):
        lang = self.context.get("lang") or requested_language(self.context.get("request"))
        return pick(obj.translations.all(), lang)


class LessonListSerializer(LocalizedMixin, serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    is_own = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = [
            "id", "chapter", "slug", "title", "title_bn", "title_ar", "title_en", "skill", "topic", "order",
            "estimated_minutes", "book_volume", "source_reference", "status", "is_own",
        ]

    @extend_schema_field(serializers.ChoiceField(choices=LearningProgress.Status.choices))
    def get_status(self, obj) -> str:
        # Learner progress status (not the editorial status).
        return self.context.get("progress", {}).get(obj.id, "not_started")

    def get_is_own(self, obj) -> bool:
        request = self.context.get("request")
        return bool(request and obj.created_by_id == request.user.id)

    def get_title(self, obj) -> str:
        t = self._translation(obj)
        return t.title if t else obj.title_bn


class LessonDetailSerializer(LessonListSerializer):
    explanation = serializers.SerializerMethodField()
    vocabulary = VocabularySerializer(many=True, read_only=True)
    expressions = ArabicExpressionSerializer(many=True, read_only=True)
    dialogues = DialogueSerializer(many=True, read_only=True)
    audio = AudioResourceSerializer(many=True, read_only=True)
    exercises = serializers.SerializerMethodField()
    course = serializers.SerializerMethodField()
    neighbours = serializers.SerializerMethodField()
    available_languages = serializers.SerializerMethodField()
    blocks = LessonBlockSerializer(many=True, read_only=True)

    class Meta(LessonListSerializer.Meta):
        fields = LessonListSerializer.Meta.fields + [
            "explanation", "explanation_bn", "explanation_en", "available_languages", "blocks", "vocabulary",
            "expressions", "dialogues", "audio", "exercises", "course", "neighbours", "toc_entry",
        ]

    def get_explanation(self, obj) -> str:
        t = self._translation(obj)
        return t.explanation if t and t.explanation else obj.explanation_bn

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=CONTENT_LANGUAGES)))
    def get_available_languages(self, obj) -> list[str]:
        """Languages the lesson text (intro + text blocks) fully exists in."""
        return lesson_languages(obj)

    @extend_schema_field(inline_serializer("LessonExerciseSummary", {
        "id": serializers.IntegerField(), "title_bn": serializers.CharField(), "kind": serializers.CharField(),
        "question_count": serializers.IntegerField()}, many=True))
    def get_exercises(self, obj) -> list[dict]:
        return [
            {"id": e.id, "title_bn": e.title_bn, "kind": e.kind, "question_count": e.questions.count()}
            for e in obj.exercises.all()
        ]

    @extend_schema_field(inline_serializer("LessonCourseInfo", {
        "id": serializers.IntegerField(), "slug": serializers.CharField(), "title_bn": serializers.CharField(),
        "track": serializers.CharField(), "unit_title_bn": serializers.CharField(),
        "chapter_title_bn": serializers.CharField()}))
    def get_course(self, obj) -> dict:
        chapter = obj.chapter
        c = chapter.unit.course
        return {"id": c.id, "slug": c.slug, "title_bn": c.title_bn, "track": c.track,
                "unit_title_bn": chapter.unit.title_bn, "chapter_title_bn": chapter.title_bn}

    @extend_schema_field(inline_serializer("LessonNeighbours", {
        "previous": serializers.IntegerField(allow_null=True), "next": serializers.IntegerField(allow_null=True)}))
    def get_neighbours(self, obj) -> dict:
        siblings = list(Lesson.objects.filter(chapter__unit__course=obj.chapter.unit.course, created_by__isnull=True,
                                              status="published")
                        .order_by("chapter__unit__order", "chapter__order", "order", "id").values_list("id", flat=True))
        if obj.id not in siblings:
            return {"previous": None, "next": None}
        i = siblings.index(obj.id)
        return {"previous": siblings[i - 1] if i > 0 else None,
                "next": siblings[i + 1] if i + 1 < len(siblings) else None}


class LessonWriteSerializer(serializers.ModelSerializer):
    """Learners use this to add their own textbook lesson references (private to them)."""

    class Meta:
        model = Lesson
        fields = [
            "id", "chapter", "title_bn", "title_ar", "title_en", "skill", "topic", "order", "estimated_minutes",
            "explanation_bn", "book_volume", "source_reference", "toc_entry",
        ]
        extra_kwargs = {"title_bn": {"required": False}}  # filled from the TOC entry when one is chosen

    def validate(self, attrs):
        user = self.context["request"].user
        chapter = attrs.get("chapter") or getattr(self.instance, "chapter", None)
        entry = attrs.get("toc_entry")
        if entry is not None:
            if not entry.verified and not user.can_manage_content:
                raise serializers.ValidationError({"toc_entry": "এই সূচিপত্র এখনো যাচাই করা হয়নি।"})
            if chapter and chapter.unit.course.book_id and entry.volume.book_id != chapter.unit.course.book_id:
                raise serializers.ValidationError({"toc_entry": "এই পাঠ অন্য বইয়ের।"})
            attrs["book_volume"] = entry.volume
            if not attrs.get("source_reference"):
                attrs["source_reference"] = entry.reference()
            if not attrs.get("title_bn") and not getattr(self.instance, "title_bn", ""):
                attrs["title_bn"] = entry.title_bn or entry.title_ar
            if not attrs.get("title_ar") and not getattr(self.instance, "title_ar", ""):
                attrs["title_ar"] = entry.title_ar
        if not (attrs.get("title_bn") or getattr(self.instance, "title_bn", "")):
            raise serializers.ValidationError({"title_bn": "পাঠের নাম লিখুন অথবা সূচিপত্র থেকে পাঠ বেছে নিন।"})
        if not user.can_manage_content:
            if chapter and chapter.unit.course.track not in ("madinah", "bayna_yadayk"):
                raise serializers.ValidationError("শুধু মদিনা ও বাইনা ইয়াদাইক কোর্সে নিজের পাঠ যোগ করা যায়।")
            if not attrs.get("source_reference", getattr(self.instance, "source_reference", "")):
                raise serializers.ValidationError({"source_reference": "বইয়ের রেফারেন্স লিখুন (যেমন: বই ১, পাঠ ৩)।"})
        return attrs


class ChapterSerializer(serializers.ModelSerializer):
    lessons = serializers.SerializerMethodField()

    class Meta:
        model = Chapter
        fields = ["id", "unit", "slug", "title_bn", "title_ar", "title_en", "description_bn", "order", "book_volume",
                  "source_page_range", "textbook_verified", "lessons"]

    @extend_schema_field(LessonListSerializer(many=True))
    def get_lessons(self, obj):
        visible = self.context.get("visible_lessons")
        lessons = [lsn for lsn in obj.lessons.all() if visible is None or visible(lsn)]
        return LessonListSerializer(lessons, many=True, context=self.context).data


class UnitSerializer(serializers.ModelSerializer):
    chapters = ChapterSerializer(many=True, read_only=True)

    class Meta:
        model = Unit
        fields = ["id", "course", "slug", "title_bn", "title_ar", "title_en", "description_bn", "order", "chapters"]


class CourseListSerializer(LocalizedMixin, serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, default=0)
    completed_count = serializers.IntegerField(read_only=True, default=0)
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id", "track", "slug", "book", "title", "description", "title_bn", "title_ar", "title_en",
            "description_bn", "level", "order", "is_free", "lesson_count", "completed_count",
        ]

    def get_title(self, obj) -> str:
        t = self._translation(obj)
        return t.title if t else obj.title_bn

    def get_description(self, obj) -> str:
        t = self._translation(obj)
        return t.description if t and t.description else obj.description_bn


class CourseDetailSerializer(CourseListSerializer):
    units = UnitSerializer(many=True, read_only=True)

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["units"]
