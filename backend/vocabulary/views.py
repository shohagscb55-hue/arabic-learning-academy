from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.permissions import IsAdminOrReadOnly
from courses.models import Lesson
from courses.selectors import visible_lessons_q
from progress import services as progress_services

from .models import SavedWord, Vocabulary
from .serializers import ReviewSerializer, SavedWordSerializer, VocabularySerializer


class VocabularyViewSet(viewsets.ModelViewSet):
    serializer_class = VocabularySerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["lesson", "topic", "level", "register", "part_of_speech"]
    search_fields = ["arabic", "arabic_plain", "meaning_bn", "meaning_en", "pronunciation_bn"]

    def get_queryset(self):
        return Vocabulary.objects.filter(
            Q(lesson__isnull=True) | Q(lesson__in=Lesson.objects.filter(visible_lessons_q(self.request.user)))
        ).prefetch_related("audio", "translations")

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["saved_ids"] = set(SavedWord.objects.filter(user=self.request.user).values_list("vocabulary_id", flat=True))
        return ctx


class SavedWordViewSet(viewsets.ModelViewSet):
    queryset = SavedWord.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = SavedWordSerializer
    filterset_fields = ["box"]
    search_fields = ["vocabulary__arabic", "vocabulary__meaning_bn"]

    def get_queryset(self):
        return SavedWord.objects.filter(user=self.request.user).select_related("vocabulary").prefetch_related(
            "vocabulary__audio", "vocabulary__translations")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(user=self.request.user)
        except IntegrityError:
            raise ValidationError({"vocabulary": "শব্দটি আগেই সংরক্ষণ করা আছে।"})
        progress_services.record_activity(self.request.user, words=1)

    @action(detail=False, methods=["get"])
    def due(self, request):
        qs = self.get_queryset().filter(due_date__lte=timezone.localdate())[:30]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        word = self.get_object()
        ser = ReviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        word.review(ser.validated_data["correct"])
        progress_services.record_activity(request.user, category="revision", minutes=0.25)
        return Response(self.get_serializer(word).data)
