from django.db.models import Count, Prefetch
from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, parsers, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from core.audit import audit
from core.exceptions import error_response
from core.schema import errors

from core.permissions import IsAdminOrReadOnly
from courses.models import Lesson
from courses.selectors import visible_lessons_q

from . import toc
from .models import Book, BookEdition, BookVolume, LessonPageUpload, TocEntry
from .serializers import (
    BookEditionSerializer, BookSerializer, BookVolumeSerializer, LessonPageUploadSerializer, TocEntrySerializer,
    VerifyTocSerializer,
)

VOLUMES = BookVolume.objects.select_related("edition").annotate(
    lesson_count=Count("lessons", distinct=True), toc_count=Count("toc_entries", distinct=True))


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.prefetch_related(
        Prefetch("volumes", queryset=VOLUMES), "editions"
    )
    serializer_class = BookSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["series"]
    lookup_field = "slug"
    pagination_class = None


class BookEditionViewSet(viewsets.ModelViewSet):
    queryset = BookEdition.objects.all()
    serializer_class = BookEditionSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["book", "book__series"]
    pagination_class = None

    @extend_schema(request=VerifyTocSerializer, responses={200: BookEditionSerializer, **errors(400, 403)})
    @action(detail=True, methods=["post"], url_path="verify-toc")
    def verify_toc(self, request, pk=None):
        """Content roles confirm that this edition's TOC was checked against the printed book."""
        edition = self.get_object()
        ser = VerifyTocSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if ser.validated_data["verified"]:
            problems = toc.verify(edition, request.user)
            if problems:
                return error_response("toc_incomplete", 400, message_bn=" ".join(problems), fields={"toc": problems})
            audit(request, "toc.verified", target=edition)
        else:
            toc.unverify([edition])
            audit(request, "toc.unverified", target=edition)
        edition.refresh_from_db()
        return Response(BookEditionSerializer(edition).data)


class TocEntryViewSet(viewsets.ModelViewSet):
    """Textbook tables of contents. Learners read; content roles edit (any edit withdraws verification)."""

    serializer_class = TocEntrySerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["volume", "volume__book", "volume__book__series", "volume__edition"]
    pagination_class = None

    def get_queryset(self):
        qs = TocEntry.objects.select_related("volume__edition")
        if self.request.query_params.get("verified") in ("1", "true"):
            qs = qs.filter(volume__edition__toc_verified_at__isnull=False)
        return qs

    def _changed(self, volume):
        if volume.edition_id:
            toc.unverify([volume.edition])

    def perform_create(self, serializer):
        entry = serializer.save()
        self._changed(entry.volume)
        audit(self.request, "toc.entry_created", target=entry)

    def perform_update(self, serializer):
        entry = serializer.save()
        self._changed(entry.volume)
        audit(self.request, "toc.entry_updated", target=entry)

    def perform_destroy(self, instance):
        volume = instance.volume
        audit(self.request, "toc.entry_deleted", target=instance)
        instance.delete()
        self._changed(volume)


class BookVolumeViewSet(viewsets.ModelViewSet):
    queryset = VOLUMES
    serializer_class = BookVolumeSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["book", "book__series"]
    pagination_class = None


class LessonPageUploadViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                              mixins.DestroyModelMixin, viewsets.GenericViewSet):
    queryset = LessonPageUpload.objects.none()  # for schema generation; get_queryset() scopes per user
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
