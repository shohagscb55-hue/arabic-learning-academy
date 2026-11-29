from django.core.validators import FileExtensionValidator
from rest_framework import serializers

from .models import (
    ArabicExpression, AudioResource, Book, BookVolume, Course, CulturalTopic, Lesson, LessonPageUpload, Module,
    Vocabulary,
)


class AudioResourceSerializer(serializers.ModelSerializer):
    # Relative URL (/media/audio/...) so it works through the frontend domain, not the API host.
    file = serializers.SerializerMethodField()

    def get_file(self, obj):
        return obj.file.url if obj.file else ""

    class Meta:
        model = AudioResource
        fields = ["id", "file", "speaker", "dialect", "license_note"]


class VocabularySerializer(serializers.ModelSerializer):
    audio = AudioResourceSerializer(many=True, read_only=True)
    is_saved = serializers.SerializerMethodField()

    class Meta:
        model = Vocabulary
        fields = [
            "id", "lesson", "arabic", "arabic_plain", "pronunciation_bn", "meaning_bn", "meaning_en",
            "part_of_speech", "gender", "plural_arabic", "root", "register", "example_arabic", "example_bn",
            "topic", "level", "order", "audio", "is_saved",
        ]
        read_only_fields = ["arabic_plain"]

    def get_is_saved(self, obj):
        saved = self.context.get("saved_ids")
        return obj.id in saved if saved is not None else False


class ArabicExpressionSerializer(serializers.ModelSerializer):
    audio = AudioResourceSerializer(many=True, read_only=True)
    situation_label = serializers.CharField(source="get_situation_display", read_only=True)
    register_label = serializers.CharField(source="get_register_display", read_only=True)

    class Meta:
        model = ArabicExpression
        fields = [
            "id", "lesson", "situation", "situation_label", "register", "register_label", "arabic",
            "pronunciation_bn", "meaning_bn", "meaning_en", "example_arabic", "example_pronunciation_bn",
            "example_bn", "fusha_equivalent", "saudi_equivalent", "usage_note_bn", "level", "order", "audio",
        ]

    def validate(self, attrs):
        fusha = attrs.get("fusha_equivalent", getattr(self.instance, "fusha_equivalent", ""))
        saudi = attrs.get("saudi_equivalent", getattr(self.instance, "saudi_equivalent", ""))
        if not (fusha or saudi):
            raise serializers.ValidationError("ফুসহা অথবা সৌদি সমতুল্য রূপ দিতে হবে।")
        return attrs


class BookVolumeSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = BookVolume
        fields = ["id", "book", "number", "part", "title_en", "title_bn", "edition", "level", "lesson_count"]


class BookSerializer(serializers.ModelSerializer):
    volumes = BookVolumeSerializer(many=True, read_only=True)

    class Meta:
        model = Book
        fields = [
            "id", "series", "slug", "title_en", "title_ar", "title_bn", "authors", "publisher",
            "description_bn", "copyright_note_bn", "volumes",
        ]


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


class LessonPageUploadSerializer(serializers.ModelSerializer):
    image = serializers.FileField(
        write_only=True, validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])])
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = LessonPageUpload
        fields = ["id", "lesson", "image", "file_url", "page_number", "note_bn", "ownership_confirmed", "created_at"]
        read_only_fields = ["created_at"]

    def get_file_url(self, obj):
        return f"/api/curriculum/page-uploads/{obj.id}/file/"

    def validate_ownership_confirmed(self, value):
        if not value:
            raise serializers.ValidationError("নিশ্চিত করুন যে বইটি আপনি বৈধভাবে কিনেছেন/পেয়েছেন।")
        return value

    def validate_image(self, value):
        if value.size > 8 * 1024 * 1024:
            raise serializers.ValidationError("ফাইল ৮ MB এর বেশি হতে পারবে না।")
        return value


class CulturalTopicSerializer(serializers.ModelSerializer):
    key_phrases = ArabicExpressionSerializer(many=True, read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = CulturalTopic
        fields = [
            "id", "slug", "kind", "kind_label", "category", "category_label", "title_bn", "title_ar", "title_en",
            "body_bn", "key_phrases", "source_name", "source_url", "source_checked_on", "is_verified", "order",
        ]
