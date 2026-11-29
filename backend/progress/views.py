from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from curriculum.models import Lesson, Vocabulary
from curriculum.serializers import VocabularySerializer
from curriculum.views import visible_lessons_q

from . import services
from .models import DailyGoal, LearningNote, LearningProgress, SavedWord, today
from .serializers import (
    ActivitySerializer, DailyGoalSerializer, LearningNoteSerializer, LearningProgressSerializer,
    LessonStatusSerializer, ReviewSerializer, SavedWordSerializer, StreakSerializer,
)


def next_lesson_for(user):
    """First unfinished shared lesson, following course order (foundations first)."""
    done = LearningProgress.objects.filter(user=user, status="completed").values("lesson_id")
    return (Lesson.objects.filter(created_by__isnull=True, is_published=True, module__course__is_published=True)
            .exclude(id__in=done)
            .select_related("module__course")
            .order_by("module__course__order", "module__order", "order", "id").first())


def daily_vocabulary(user, n=5):
    """Five words per day: unseen words from the learner's level, stable for the whole day."""
    import random
    saved = SavedWord.objects.filter(user=user).values("vocabulary_id")
    ids = list(Vocabulary.objects.filter(Q(lesson__isnull=True) | Q(lesson__created_by__isnull=True))
               .exclude(id__in=saved).exclude(part_of_speech="letter").values_list("id", flat=True))
    rnd = random.Random(f"{user.id}-{today()}")
    picked = rnd.sample(ids, min(n, len(ids)))
    return Vocabulary.objects.filter(id__in=picked).prefetch_related("audio")


class DashboardView(APIView):
    def get(self, request):
        user = request.user
        goal = services.get_today_goal(user)
        streak = services.get_streak(user)
        nxt = next_lesson_for(user)
        week_ago = today() - timedelta(days=6)
        week = {g.date: g for g in DailyGoal.objects.filter(user=user, date__gte=week_ago)}
        return Response({
            "today": DailyGoalSerializer(goal).data,
            "streak": StreakSerializer(streak).data,
            "next_lesson": {"id": nxt.id, "title_bn": nxt.title_bn, "course_title_bn": nxt.module.course.title_bn,
                            "course_slug": nxt.module.course.slug, "estimated_minutes": nxt.estimated_minutes}
            if nxt else None,
            "daily_vocabulary": VocabularySerializer(daily_vocabulary(user), many=True,
                                                     context={"saved_ids": set()}).data,
            "words_due": SavedWord.objects.filter(user=user, due_date__lte=today()).count(),
            "saved_words": SavedWord.objects.filter(user=user).count(),
            "lessons_completed": LearningProgress.objects.filter(user=user, status="completed").count(),
            "weak_topics": services.weak_topics(user),
            "week": [{"date": (week_ago + timedelta(days=i)).isoformat(),
                      "percent": week[week_ago + timedelta(days=i)].percent if (week_ago + timedelta(days=i)) in week else 0}
                     for i in range(7)],
        })


class TodayGoalView(generics.RetrieveUpdateAPIView):
    serializer_class = DailyGoalSerializer

    def get_object(self):
        return services.get_today_goal(self.request.user)


class ActivityView(APIView):
    """Log study minutes (e.g. listening or speaking practice done in the browser)."""

    def post(self, request):
        ser = ActivitySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        goal = services.record_activity(request.user, **ser.validated_data)
        return Response(DailyGoalSerializer(goal).data)


class GoalHistoryView(generics.ListAPIView):
    serializer_class = DailyGoalSerializer

    def get_queryset(self):
        return DailyGoal.objects.filter(user=self.request.user)


class LessonProgressViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LearningProgressSerializer
    filterset_fields = ["status", "lesson__module__course__slug"]

    def get_queryset(self):
        return LearningProgress.objects.filter(user=self.request.user).select_related("lesson__module__course")

    @action(detail=False, methods=["post"])
    def mark(self, request):
        ser = LessonStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        lesson = get_object_or_404(Lesson.objects.filter(visible_lessons_q(request.user)), pk=ser.validated_data["lesson"])
        if ser.validated_data["status"] == "completed" and lesson.exercises.filter(questions__isnull=False).exists():
            raise ValidationError({"status": "এই পাঠের অনুশীলন শেষ করলে পাঠটি সম্পন্ন হবে।"})
        progress = services.mark_lesson(request.user, lesson, status=ser.validated_data["status"])
        return Response(LearningProgressSerializer(progress).data)


class SavedWordViewSet(viewsets.ModelViewSet):
    serializer_class = SavedWordSerializer
    filterset_fields = ["box"]
    search_fields = ["vocabulary__arabic", "vocabulary__meaning_bn"]

    def get_queryset(self):
        return SavedWord.objects.filter(user=self.request.user).select_related("vocabulary").prefetch_related(
            "vocabulary__audio")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(user=self.request.user)
        except IntegrityError:
            raise ValidationError({"vocabulary": "শব্দটি আগেই সংরক্ষণ করা আছে।"})
        services.record_activity(self.request.user, words=1)

    @action(detail=False, methods=["get"])
    def due(self, request):
        qs = self.get_queryset().filter(due_date__lte=today())[:30]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        word = self.get_object()
        ser = ReviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        word.review(ser.validated_data["correct"])
        services.record_activity(request.user, category="revision", minutes=0.25)
        return Response(self.get_serializer(word).data)


class LearningNoteViewSet(viewsets.ModelViewSet):
    serializer_class = LearningNoteSerializer
    filterset_fields = ["lesson", "video", "pinned"]
    search_fields = ["title", "body"]

    def get_queryset(self):
        return LearningNote.objects.filter(user=self.request.user).select_related("lesson", "video")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class MonthlyReportView(APIView):
    def get(self, request):
        now = timezone.localdate()
        try:
            year = int(request.query_params.get("year", now.year))
            month = int(request.query_params.get("month", now.month))
            if not 1 <= month <= 12 or not 2000 <= year <= 2100:
                raise ValueError
        except ValueError:
            return Response({"detail": "Invalid year/month."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(services.monthly_report(request.user, year, month))


class WeakTopicsView(APIView):
    def get(self, request):
        return Response(services.weak_topics(request.user, limit=10))
