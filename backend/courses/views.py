from django.db.models import Count, Prefetch, Q
from rest_framework import permissions, viewsets
from rest_framework.exceptions import PermissionDenied

from core.permissions import IsAdminOrReadOnly

from .models import Course, Lesson, Module
from .selectors import progress_map, visible_lessons_q
from .serializers import (
    CourseDetailSerializer, CourseListSerializer, LessonDetailSerializer, LessonListSerializer, LessonWriteSerializer,
    ModuleSerializer,
)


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
