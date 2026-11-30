"""Lesson blocks: serialization, language availability, prefetching, and plain-text extraction."""
from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema_field, inline_serializer
from rest_framework import serializers

from audio.serializers import AudioResourceSerializer
from core.models import PublishStatus
from core.translation import CONTENT_LANGUAGES, pick, requested_language
from saudi_arabic.models import ArabicExpression, Dialogue
from saudi_arabic.serializers import ArabicExpressionSerializer, DialogueSerializer, variants_prefetch
from vocabulary.models import Vocabulary
from vocabulary.serializers import VocabularySerializer

from .models import Lesson, LessonBlock

TEXT_KINDS = LessonBlock.TEXT_KINDS


def blocks_prefetch(prefix: str = "", *, include_unpublished: bool = False) -> list:
    """prefetch_related() arguments for rendering a lesson's blocks (prefix e.g. "" on Lesson querysets).
    include_unpublished: CMS preview shows phrases that are still in review."""
    phrases = ArabicExpression.objects.all() if include_unpublished else ArabicExpression.objects.filter(status=PublishStatus.PUBLISHED)
    published_phrases = phrases.prefetch_related(
        "audio", "translations", variants_prefetch())
    words = Vocabulary.objects.prefetch_related("audio", "translations").order_by("order", "id")
    return [
        Prefetch(f"{prefix}blocks", queryset=LessonBlock.objects.order_by("order", "id").select_related("audio").prefetch_related(
            "translations",
            Prefetch("vocabulary", queryset=words),
            Prefetch("expressions", queryset=published_phrases.order_by("order", "id")),
            Prefetch("dialogue", queryset=Dialogue.all_objects.prefetch_related("lines")),
            Prefetch("exercise__questions"),
            Prefetch("review_lessons", queryset=Lesson.objects.prefetch_related(
                "translations", Prefetch("vocabulary", queryset=words)).order_by("order", "id")),
        )),
    ]


def lesson_languages(lesson) -> list[str]:
    """Languages in which the lesson's *text* fully exists: every text block (and the intro, if any)."""
    langs = {code for code, _ in CONTENT_LANGUAGES}
    texts = [b for b in lesson.blocks.all() if b.kind in TEXT_KINDS]
    for block in texts:
        langs &= {"bn"} | {t.language for t in block.translations.all() if t.body}
    if lesson.explanation_bn:
        langs &= {"bn"} | {t.language for t in lesson.translations.all() if t.explanation}
    return sorted(langs)


def plain_text(lesson, limit: int | None = None) -> str:
    """Bengali text of the lesson (intro + text blocks), e.g. for the AI teacher's context."""
    parts = [lesson.explanation_bn] if lesson.explanation_bn else []
    for b in lesson.blocks.all():
        if b.kind in TEXT_KINDS:
            parts.append((f"## {b.title_bn}\n" if b.title_bn else "") + b.body_bn)
    text = "\n\n".join(parts)
    return text[:limit] if limit else text


class LessonBlockSerializer(serializers.ModelSerializer):
    """A block localized to the requested language (falls back to Bengali; `body_language` says which)."""

    title = serializers.SerializerMethodField()
    body = serializers.SerializerMethodField()
    body_language = serializers.SerializerMethodField()
    vocabulary = VocabularySerializer(many=True, read_only=True)
    expressions = ArabicExpressionSerializer(many=True, read_only=True)
    dialogue = serializers.SerializerMethodField()
    exercise = serializers.SerializerMethodField()
    audio = AudioResourceSerializer(read_only=True, allow_null=True)
    review = serializers.SerializerMethodField()

    class Meta:
        model = LessonBlock
        fields = ["id", "kind", "order", "title", "body", "body_language", "vocabulary", "expressions", "dialogue",
                  "exercise", "audio", "review"]

    def _lang(self):
        return self.context.get("lang") or requested_language(self.context.get("request"))

    def _row(self, obj):
        lang = self._lang()
        rows = {t.language: t for t in obj.translations.all()}
        if lang in rows and (rows[lang].body or obj.kind not in TEXT_KINDS):
            return lang, rows[lang]
        return "bn", rows.get("bn")

    def get_title(self, obj) -> str:
        lang, row = self._row(obj)
        return (row.title if row and row.title else "") or obj.title_bn

    def get_body(self, obj) -> str:
        lang, row = self._row(obj)
        return (row.body if row and row.body else "") or obj.body_bn

    @extend_schema_field(serializers.ChoiceField(choices=CONTENT_LANGUAGES))
    def get_body_language(self, obj) -> str:
        return self._row(obj)[0]

    @extend_schema_field(DialogueSerializer(allow_null=True))
    def get_dialogue(self, obj):
        d = obj.dialogue
        if d is None or d.deleted_at is not None:
            return None
        if d.status != PublishStatus.PUBLISHED and not self.context.get("preview"):
            return None
        return DialogueSerializer(d, context=self.context).data

    @extend_schema_field(inline_serializer("BlockExercise", {
        "id": serializers.IntegerField(), "title_bn": serializers.CharField(), "kind": serializers.CharField(),
        "question_count": serializers.IntegerField()}, allow_null=True))
    def get_exercise(self, obj):
        e = obj.exercise
        if e is None:
            return None
        return {"id": e.id, "title_bn": e.title_bn, "kind": e.kind, "question_count": len(e.questions.all())}

    @extend_schema_field(inline_serializer("BlockReviewLesson", {
        "id": serializers.IntegerField(), "title": serializers.CharField(),
        "words": VocabularySerializer(many=True)}, many=True))
    def get_review(self, obj) -> list[dict]:
        lang, out = self._lang(), []
        for lesson in obj.review_lessons.all():
            if lesson.created_by_id is not None or lesson.status != PublishStatus.PUBLISHED:
                continue
            t = pick(lesson.translations.all(), lang)
            words = [w for w in lesson.vocabulary.all() if w.part_of_speech != "letter"] or list(lesson.vocabulary.all())
            out.append({"id": lesson.id, "title": t.title if t else lesson.title_bn,
                        "words": VocabularySerializer(words, many=True, context=self.context).data})
        return out


class LessonBlockWriteSerializer(serializers.ModelSerializer):
    """Content roles compose lessons from blocks (shared lessons only)."""

    class Meta:
        model = LessonBlock
        fields = ["id", "lesson", "kind", "order", "title_bn", "title_en", "body_bn", "body_en", "vocabulary",
                  "expressions", "dialogue", "exercise", "audio", "review_lessons"]

    def validate(self, attrs):
        lesson = attrs.get("lesson") or getattr(self.instance, "lesson", None)
        if lesson and lesson.created_by_id is not None:
            raise serializers.ValidationError("শিক্ষার্থীর নিজের রেফারেন্স পাঠে ব্লক যোগ করা যায় না।")
        kind = attrs.get("kind", getattr(self.instance, "kind", ""))
        body = attrs.get("body_bn", getattr(self.instance, "body_bn", ""))
        if kind in TEXT_KINDS and not (body or "").strip():
            raise serializers.ValidationError({"body_bn": "লেখা-ব্লকে বাংলা লেখা দিতে হবে।"})
        for kind_, field in (("dialogue", "dialogue"), ("exercise", "exercise"), ("audio", "audio")):
            if kind == kind_ and not attrs.get(field, getattr(self.instance, field, None)):
                raise serializers.ValidationError({field: f"এই ব্লকের জন্য {field} বেছে নিন।"})
        return attrs


__all__ = ["LessonBlockSerializer", "LessonBlockWriteSerializer", "blocks_prefetch", "lesson_languages",
           "plain_text"]
