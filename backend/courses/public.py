"""Public (no login) read-only API for the website and the app's guest mode.

Only shared, published content in published courses. Nothing user-specific (no progress, no private
textbook references) and no answer keys. Responses may be cached by the website (ISR) and by CDNs.
"""
from django.db.models import Count, Prefetch, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field, inline_serializer
from rest_framework import generics, serializers

from audio.serializers import AudioResourceSerializer
from core.models import PublishStatus
from core.public import PublicAPIMixin, localized
from core.translation import CONTENT_LANGUAGES, pick
from saudi_arabic.models import ArabicExpression, Dialogue
from saudi_arabic.serializers import ArabicExpressionSerializer, DialogueSerializer, variants_prefetch
from vocabulary.serializers import VocabularySerializer

from .blocks import LessonBlockSerializer, blocks_prefetch, lesson_languages
from .models import Chapter, Course, Lesson, Unit

PUBLISHED = PublishStatus.PUBLISHED
SHARED_LESSON = Q(created_by__isnull=True, status=PUBLISHED)

LANG_PARAM = OpenApiParameter("lang", str, enum=[c for c, _ in CONTENT_LANGUAGES], required=False,
                              description="Content language (also Accept-Language); falls back to Bengali.")


def public_lessons():
    return Lesson.objects.filter(SHARED_LESSON, chapter__unit__course__status=PUBLISHED)


class _Localized(serializers.Serializer):
    def lang(self):
        return self.context["lang"]


class PublicLessonSummarySerializer(_Localized, serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    has_translation = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ["id", "slug", "title", "title_bn", "title_ar", "skill", "topic", "estimated_minutes",
                  "has_translation", "updated_at"]

    def get_title(self, obj) -> str:
        t = pick(obj.translations.all(), self.lang())
        return t.title if t else obj.title_bn

    def get_has_translation(self, obj) -> bool:
        """True when the lesson text exists in the requested language (not a Bengali fallback)."""
        return self.lang() in lesson_languages(obj)


class PublicChapterSerializer(_Localized, serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    lessons = serializers.SerializerMethodField()

    class Meta:
        model = Chapter
        fields = ["id", "slug", "title", "title_ar", "order", "lessons"]

    def get_title(self, obj) -> str:
        return localized(obj, "title", self.lang())

    @extend_schema_field(PublicLessonSummarySerializer(many=True))
    def get_lessons(self, obj):
        return PublicLessonSummarySerializer(obj.lessons.all(), many=True, context=self.context).data


class PublicUnitSerializer(_Localized, serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    chapters = PublicChapterSerializer(many=True, read_only=True)

    class Meta:
        model = Unit
        fields = ["id", "slug", "title", "title_ar", "order", "chapters"]

    def get_title(self, obj) -> str:
        return localized(obj, "title", self.lang())


class PublicCourseSerializer(_Localized, serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    lesson_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Course
        fields = ["id", "slug", "track", "title", "title_ar", "description", "level", "is_free", "lesson_count",
                  "updated_at"]

    def get_title(self, obj) -> str:
        t = pick(obj.translations.all(), self.lang())
        return t.title if t else obj.title_bn

    def get_description(self, obj) -> str:
        t = pick(obj.translations.all(), self.lang())
        return (t.description if t and t.description else "") or obj.description_bn


class PublicCourseDetailSerializer(PublicCourseSerializer):
    units = PublicUnitSerializer(many=True, read_only=True)

    class Meta(PublicCourseSerializer.Meta):
        fields = PublicCourseSerializer.Meta.fields + ["units"]


class PublicLessonSerializer(PublicLessonSummarySerializer):
    explanation = serializers.SerializerMethodField()
    explanation_language = serializers.SerializerMethodField()
    available_languages = serializers.SerializerMethodField()
    vocabulary = VocabularySerializer(many=True, read_only=True)
    expressions = ArabicExpressionSerializer(many=True, read_only=True)
    dialogues = DialogueSerializer(many=True, read_only=True)
    audio = AudioResourceSerializer(many=True, read_only=True)
    blocks = LessonBlockSerializer(many=True, read_only=True)
    course = serializers.SerializerMethodField()
    neighbours = serializers.SerializerMethodField()
    exercise_count = serializers.SerializerMethodField()

    class Meta(PublicLessonSummarySerializer.Meta):
        fields = PublicLessonSummarySerializer.Meta.fields + [
            "explanation", "explanation_language", "available_languages", "blocks", "vocabulary", "expressions", "dialogues",
            "audio", "course", "neighbours", "exercise_count", "published_at",
        ]

    def _explained(self, obj):
        lang = self.lang()
        rows = {t.language: t for t in obj.translations.all() if t.explanation}
        if lang in rows:
            return lang, rows[lang].explanation
        return "bn", obj.explanation_bn

    def get_explanation(self, obj) -> str:
        return self._explained(obj)[1]

    @extend_schema_field(serializers.ChoiceField(choices=CONTENT_LANGUAGES))
    def get_explanation_language(self, obj) -> str:
        """Language the explanation is actually in (Bengali when no translation exists yet)."""
        return self._explained(obj)[0]

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=CONTENT_LANGUAGES)))
    def get_available_languages(self, obj) -> list[str]:
        """Languages the lesson text (intro + text blocks) fully exists in."""
        return lesson_languages(obj)

    @extend_schema_field(inline_serializer("PublicLessonCourse", {
        "slug": serializers.CharField(), "title": serializers.CharField(), "track": serializers.CharField(),
        "unit_title": serializers.CharField(), "chapter_title": serializers.CharField()}))
    def get_course(self, obj) -> dict:
        chapter, lang = obj.chapter, self.lang()
        course = chapter.unit.course
        t = pick(course.translations.all(), lang)
        return {"slug": course.slug, "title": t.title if t else course.title_bn, "track": course.track,
                "unit_title": localized(chapter.unit, "title", lang), "chapter_title": localized(chapter, "title", lang)}

    @extend_schema_field(inline_serializer("PublicLessonNeighbours", {
        "previous": serializers.IntegerField(allow_null=True), "next": serializers.IntegerField(allow_null=True)}))
    def get_neighbours(self, obj) -> dict:
        ids = list(public_lessons().filter(chapter__unit__course=obj.chapter.unit.course)
                   .order_by("chapter__unit__order", "chapter__order", "order", "id").values_list("id", flat=True))
        i = ids.index(obj.id)
        return {"previous": ids[i - 1] if i > 0 else None, "next": ids[i + 1] if i + 1 < len(ids) else None}

    def get_exercise_count(self, obj) -> int:
        return obj.exercises.count()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        from django.conf import settings
        data["premium_locked"] = settings.SUBSCRIPTIONS_ENABLED and not instance.chapter.unit.course.is_free
        if data["premium_locked"]:  # title and outline stay visible; the lesson itself is for members
            data.update(explanation="", blocks=[], vocabulary=[], expressions=[], dialogues=[], audio=[])
        return data


@extend_schema(tags=["public"], parameters=[LANG_PARAM])
class PublicCourseList(PublicAPIMixin, generics.ListAPIView):
    """Published courses (no login)."""

    serializer_class = PublicCourseSerializer
    pagination_class = None

    def get_queryset(self):
        return published_courses()


def published_courses():
    return (Course.objects.filter(status=PUBLISHED).prefetch_related("translations")
                .annotate(lesson_count=Count("units__chapters__lessons", distinct=True,
                                             filter=Q(units__chapters__lessons__created_by__isnull=True,
                                                      units__chapters__lessons__status=PUBLISHED,
                                                      units__chapters__lessons__deleted_at__isnull=True))))


@extend_schema(tags=["public"], parameters=[LANG_PARAM])
class PublicCourseDetail(PublicAPIMixin, generics.RetrieveAPIView):
    """Course outline: units → chapters → published lessons (no login)."""

    serializer_class = PublicCourseDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        lessons = (Lesson.objects.filter(SHARED_LESSON).prefetch_related("translations", "blocks__translations")
                   .order_by("order", "id"))
        return published_courses().prefetch_related(
            Prefetch("units", queryset=Unit.objects.order_by("order", "id")),
            Prefetch("units__chapters", queryset=Chapter.objects.order_by("order", "id")),
            Prefetch("units__chapters__lessons", queryset=lessons),
        )


@extend_schema(tags=["public"], parameters=[LANG_PARAM])
class PublicLessonDetail(PublicAPIMixin, generics.RetrieveAPIView):
    """One published lesson with its words, phrases and dialogues (no login, no answer keys)."""

    serializer_class = PublicLessonSerializer

    def get_queryset(self):
        return public_lessons().select_related("chapter__unit__course").prefetch_related(
            "translations", "chapter__unit__course__translations", "audio", "exercises",
            "vocabulary__audio", "vocabulary__translations",
            Prefetch("expressions", queryset=ArabicExpression.objects.filter(status=PUBLISHED)
                     .prefetch_related("audio", "translations", variants_prefetch())),
            Prefetch("dialogues", queryset=Dialogue.objects.filter(status=PUBLISHED).prefetch_related("lines")),
            *blocks_prefetch(),
        )


__all__ = ["PublicCourseList", "PublicCourseDetail", "PublicLessonDetail"]
