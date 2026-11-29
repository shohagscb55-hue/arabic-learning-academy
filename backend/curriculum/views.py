from django.db.models import Count, Prefetch, Q
from django.http import FileResponse
from rest_framework import mixins, parsers, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied

from core.permissions import IsAdminOrReadOnly

from .models import (
    ArabicExpression, Book, BookVolume, Course, CulturalTopic, Lesson, LessonPageUpload, Module, Vocabulary,
)
from .serializers import (
    ArabicExpressionSerializer, BookSerializer, BookVolumeSerializer, CourseDetailSerializer, CourseListSerializer,
    CulturalTopicSerializer, LessonDetailSerializer, LessonListSerializer, LessonPageUploadSerializer,
    LessonWriteSerializer, ModuleSerializer, VocabularySerializer,
)


def visible_lessons_q(user):
    """Shared published lessons plus the learner's own textbook-reference lessons."""
    return Q(created_by__isnull=True, is_published=True) | Q(created_by=user)


def progress_map(user):
    from progress.models import LearningProgress
    return dict(LearningProgress.objects.filter(user=user).values_list("lesson_id", "status"))


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.prefetch_related(
        Prefetch("volumes", queryset=BookVolume.objects.annotate(lesson_count=Count("lessons")))
    )
    serializer_class = BookSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["series"]
    lookup_field = "slug"
    pagination_class = None


class BookVolumeViewSet(viewsets.ModelViewSet):
    queryset = BookVolume.objects.annotate(lesson_count=Count("lessons"))
    serializer_class = BookVolumeSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["book", "book__series"]
    pagination_class = None


class CourseViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["track", "level"]
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        user = self.request.user
        shared = Q(modules__lessons__created_by__isnull=True, modules__lessons__is_published=True)
        qs = Course.objects.filter(is_published=True).annotate(
            lesson_count=Count("modules__lessons", filter=shared, distinct=True),
            completed_count=Count(
                "modules__lessons__progress_records",
                filter=shared & Q(modules__lessons__progress_records__user=user,
                                  modules__lessons__progress_records__status="completed"),
                distinct=True,
            ),
        )
        if self.action == "retrieve":
            qs = qs.prefetch_related(Prefetch(
                "modules__lessons", queryset=Lesson.objects.filter(visible_lessons_q(user)).order_by("order", "id")
            ))
        return qs

    def get_serializer_class(self):
        return CourseDetailSerializer if self.action == "retrieve" else CourseListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.is_authenticated:
            ctx["progress"] = progress_map(self.request.user)
        return ctx


class ModuleViewSet(viewsets.ModelViewSet):
    queryset = Module.objects.select_related("course").prefetch_related("lessons")
    serializer_class = ModuleSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["course", "course__slug"]
    pagination_class = None

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        ctx["progress"] = progress_map(user)
        ctx["visible_lessons"] = lambda lsn: (lsn.created_by_id is None and lsn.is_published) or lsn.created_by_id == user.id
        return ctx


class LessonViewSet(viewsets.ModelViewSet):
    """Shared lessons are read-only for learners; learners may create/edit/delete their own references."""

    filterset_fields = ["module", "module__course__slug", "module__course__track", "skill", "topic", "book_volume"]
    search_fields = ["title_bn", "title_en", "title_ar", "topic"]

    def get_queryset(self):
        qs = Lesson.objects.filter(visible_lessons_q(self.request.user)).select_related("module__course")
        if self.action == "retrieve":
            qs = qs.prefetch_related("vocabulary__audio", "expressions__audio", "audio", "exercises__questions")
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return LessonWriteSerializer
        return LessonDetailSerializer if self.action == "retrieve" else LessonListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["progress"] = progress_map(self.request.user)
        return ctx

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(created_by=None if user.is_staff and self.request.data.get("shared") else user)

    def check_object_permissions(self, request, obj):
        """Runs in get_object(), i.e. before the serializer validates, so learners get 403 not 400."""
        super().check_object_permissions(request, obj)
        if request.method not in permissions.SAFE_METHODS and not (
                request.user.is_staff or obj.created_by_id == request.user.id):
            raise PermissionDenied("শুধু নিজের তৈরি পাঠ পরিবর্তন করা যায়।")


class VocabularyViewSet(viewsets.ModelViewSet):
    serializer_class = VocabularySerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["lesson", "topic", "level", "register", "part_of_speech"]
    search_fields = ["arabic", "arabic_plain", "meaning_bn", "meaning_en", "pronunciation_bn"]

    def get_queryset(self):
        return Vocabulary.objects.filter(
            Q(lesson__isnull=True) | Q(lesson__in=Lesson.objects.filter(visible_lessons_q(self.request.user)))
        ).prefetch_related("audio")

    def get_serializer_context(self):
        from progress.models import SavedWord
        ctx = super().get_serializer_context()
        ctx["saved_ids"] = set(SavedWord.objects.filter(user=self.request.user).values_list("vocabulary_id", flat=True))
        return ctx


class ArabicExpressionViewSet(viewsets.ModelViewSet):
    queryset = ArabicExpression.objects.prefetch_related("audio")
    serializer_class = ArabicExpressionSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["situation", "register", "level", "lesson"]
    search_fields = ["arabic", "meaning_bn", "meaning_en", "pronunciation_bn", "fusha_equivalent", "saudi_equivalent"]


class CulturalTopicViewSet(viewsets.ModelViewSet):
    queryset = CulturalTopic.objects.prefetch_related("key_phrases__audio")
    serializer_class = CulturalTopicSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["kind", "category"]
    search_fields = ["title_bn", "title_en", "body_bn"]
    lookup_field = "slug"
    pagination_class = None


class LessonPageUploadViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                              mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = LessonPageUploadSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    filterset_fields = ["lesson"]

    def get_queryset(self):
        return LessonPageUpload.objects.filter(user=self.request.user)

    @action(detail=True, methods=["get"])
    def file(self, request, pk=None):
        """Private download: book pages are never served from the public media URL."""
        upload = self.get_object()
        return FileResponse(upload.image.open("rb"), filename=upload.image.name.rsplit("/", 1)[-1])

    def perform_create(self, serializer):
        lesson = serializer.validated_data["lesson"]
        if not Lesson.objects.filter(visible_lessons_q(self.request.user), pk=lesson.pk).exists():
            raise PermissionDenied()
        serializer.save(user=self.request.user)
