from django.db.models import Count, Prefetch, Q
from rest_framework import permissions, viewsets
from rest_framework.response import Response

from core.exceptions import error_response
from rest_framework.exceptions import PermissionDenied

from core.models import PublishStatus
from core.permissions import IsAdminOrReadOnly

from saudi_arabic.serializers import variants_prefetch

from .blocks import LessonBlockWriteSerializer, blocks_prefetch
from .models import Chapter, Course, Lesson, LessonBlock, Unit
from .selectors import progress_map, visible_lessons_q
from .serializers import (
    ChapterSerializer, CourseDetailSerializer, CourseListSerializer, LessonDetailSerializer, LessonListSerializer,
    LessonWriteSerializer, UnitSerializer,
)

LESSONS = "units__chapters__lessons"


def _visible_lesson_fn(user):
    def visible(lsn):
        return (lsn.created_by_id is None and lsn.status == PublishStatus.PUBLISHED) or lsn.created_by_id == user.id
    return visible


class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.none()  # for schema generation; get_queryset() scopes per user
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["track", "level"]
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        user = self.request.user
        shared = Q(**{f"{LESSONS}__created_by__isnull": True, f"{LESSONS}__status": PublishStatus.PUBLISHED,
                      f"{LESSONS}__deleted_at__isnull": True})
        qs = Course.objects.filter(status=PublishStatus.PUBLISHED).prefetch_related("translations").annotate(
            lesson_count=Count(LESSONS, filter=shared, distinct=True),
            completed_count=Count(
                f"{LESSONS}__progress_records",
                filter=shared & Q(**{f"{LESSONS}__progress_records__user": user,
                                     f"{LESSONS}__progress_records__status": "completed"}),
                distinct=True,
            ),
        )
        if self.action == "retrieve":
            qs = qs.prefetch_related(
                "units__chapters",
                Prefetch(LESSONS, queryset=Lesson.objects.filter(visible_lessons_q(user))
                         .prefetch_related("translations").order_by("order", "id")),
            )
        return qs

    def get_serializer_class(self):
        return CourseDetailSerializer if self.action == "retrieve" else CourseListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.is_authenticated:
            ctx["progress"] = progress_map(self.request.user)
        return ctx


class UnitViewSet(viewsets.ModelViewSet):
    queryset = Unit.objects.select_related("course").prefetch_related("chapters__lessons__translations")
    serializer_class = UnitSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["course", "course__slug"]
    pagination_class = None

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["progress"] = progress_map(self.request.user)
        ctx["visible_lessons"] = _visible_lesson_fn(self.request.user)
        return ctx


class ChapterViewSet(viewsets.ModelViewSet):
    queryset = Chapter.objects.select_related("unit__course").prefetch_related("lessons__translations")
    serializer_class = ChapterSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["unit", "unit__course__slug", "book_volume"]
    pagination_class = None

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["progress"] = progress_map(self.request.user)
        ctx["visible_lessons"] = _visible_lesson_fn(self.request.user)
        return ctx


class LessonViewSet(viewsets.ModelViewSet):
    """Shared lessons are read-only for learners; learners may create/edit/delete their own references."""

    queryset = Lesson.objects.none()  # for schema generation; get_queryset() scopes per user
    filterset_fields = {
        "chapter": ["exact"], "chapter__unit": ["exact"], "chapter__unit__course__slug": ["exact"],
        "chapter__unit__course__track": ["exact"], "skill": ["exact"], "topic": ["exact"], "book_volume": ["exact"],
    }
    search_fields = ["title_bn", "title_en", "title_ar", "topic"]

    def get_queryset(self):
        user = self.request.user
        visible = visible_lessons_q(user)
        if user.can_author:  # authors also open drafts and lessons in review (to edit them)
            visible |= Q(created_by__isnull=True)
        qs = Lesson.objects.filter(visible).select_related("chapter__unit__course").prefetch_related("translations")
        if self.action == "retrieve":
            qs = qs.prefetch_related("vocabulary__audio", "expressions__audio", variants_prefetch("expressions__"),
                                     "dialogues__lines", "audio",
                                     "exercises__questions", *blocks_prefetch())
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return LessonWriteSerializer
        return LessonDetailSerializer if self.action == "retrieve" else LessonListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["progress"] = progress_map(self.request.user)
        return ctx

    def retrieve(self, request, *args, **kwargs):
        from subscriptions.entitlements import can_open_lesson
        lesson = self.get_object()
        if not can_open_lesson(request.user, lesson):
            return error_response("premium_required", 403, message_bn="এই পাঠটি প্রিমিয়াম সদস্যদের জন্য।",
                                  title_bn=lesson.title_bn)
        return Response(self.get_serializer(lesson).data)

    def perform_create(self, serializer):
        user = self.request.user
        if user.can_author and self.request.data.get("shared"):
            serializer.save(created_by=None, status=PublishStatus.DRAFT)  # shared content goes through review
        else:
            serializer.save(created_by=user, status=PublishStatus.PUBLISHED)  # private reference, visible only to owner

    def perform_destroy(self, instance):
        instance.soft_delete()

    def check_object_permissions(self, request, obj):
        """Runs in get_object(), i.e. before the serializer validates, so learners get 403 not 400."""
        super().check_object_permissions(request, obj)
        if request.method in permissions.SAFE_METHODS:
            return
        user = request.user
        if obj.created_by_id is not None:  # a learner's private textbook reference
            if obj.created_by_id != user.id:
                raise PermissionDenied("শুধু নিজের তৈরি পাঠ পরিবর্তন করা যায়।")
            return
        if not user.can_author:
            raise PermissionDenied("শুধু নিজের তৈরি পাঠ পরিবর্তন করা যায়।")
        if not user.can_publish and (request.method == "DELETE" or obj.status in ("published", "archived")):
            raise PermissionDenied("প্রকাশিত পাঠ বদলাতে বা মুছতে পারেন কেবল কনটেন্ট ম্যানেজার বা অ্যাডমিন।")


class LessonBlockViewSet(viewsets.ModelViewSet):
    """Compose shared lessons from blocks (content roles write; learners only read blocks of visible lessons)."""

    queryset = LessonBlock.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = LessonBlockWriteSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["lesson", "kind"]
    pagination_class = None

    def get_queryset(self):
        lessons = Lesson.objects.filter(visible_lessons_q(self.request.user))
        qs = LessonBlock.objects.prefetch_related("vocabulary", "expressions", "review_lessons")
        return qs if self.request.user.can_author else qs.filter(lesson__in=lessons)

    def _check_lesson(self, lesson):
        if not self.request.user.can_publish and lesson.status in ("published", "archived"):
            raise PermissionDenied("প্রকাশিত পাঠের ব্লক বদলাতে পারেন কেবল কনটেন্ট ম্যানেজার বা অ্যাডমিন।")

    def perform_create(self, serializer):
        self._check_lesson(serializer.validated_data["lesson"])
        serializer.save()

    def perform_update(self, serializer):
        self._check_lesson(serializer.validated_data.get("lesson", serializer.instance.lesson))
        serializer.save()
