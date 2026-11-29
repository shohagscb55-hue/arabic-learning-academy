from django.db.models import Count, Prefetch
from django.http import FileResponse
from rest_framework import mixins, parsers, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied

from core.permissions import IsAdminOrReadOnly
from courses.models import Lesson
from courses.selectors import visible_lessons_q

from .models import Book, BookEdition, BookVolume, LessonPageUpload
from .serializers import BookEditionSerializer, BookSerializer, BookVolumeSerializer, LessonPageUploadSerializer


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.prefetch_related(
        Prefetch("volumes", queryset=BookVolume.objects.annotate(lesson_count=Count("lessons"))), "editions"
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


class BookVolumeViewSet(viewsets.ModelViewSet):
    queryset = BookVolume.objects.annotate(lesson_count=Count("lessons"))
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
