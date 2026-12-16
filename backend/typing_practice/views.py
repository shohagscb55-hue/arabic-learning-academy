"""Arabic typing practice API (/api/v1/typing/)."""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from datetime import timedelta

from django.db.models import Avg, Count, Max, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_response
from progress.services import record_activity
from core.schema import errors

from .lookup import lookup
from .models import ArabicLetter, TypingLesson, TypingLetterStat, TypingProgress, TypingSession
from .serializers import (ArabicLetterSerializer, TypingLessonSerializer, TypingProgressSerializer,
                          TypingSessionCreateSerializer, TypingSessionSerializer, TypingStatsSerializer)

PASS_ACCURACY = Decimal("90")  # a lesson counts as completed when finished with at least this accuracy


@extend_schema(tags=["typing"])
class LetterListView(generics.ListAPIView):
    """Every typeable character: letters, hamza forms / special letters and diacritics, with audio links.

    The page loads this once and keeps the audio in memory, so typing never waits for the network.
    """

    permission_classes = [permissions.AllowAny]
    serializer_class = ArabicLetterSerializer
    pagination_class = None
    queryset = ArabicLetter.objects.filter(is_active=True)


WORD_MATCH = inline_serializer("TypingWordMatch", {
    "kind": serializers.ChoiceField(choices=["vocabulary", "expression"]), "id": serializers.IntegerField(),
    "arabic": serializers.CharField(help_text="The academy's spelling, with tashkeel"),
    "pronunciation_bn": serializers.CharField(), "meaning_bn": serializers.CharField(),
    "register": serializers.CharField(help_text="fusha, saudi or both"),
    "exact": serializers.BooleanField(help_text="False when found only without الـ / with another alif form"),
    "audio_url": serializers.CharField(allow_null=True, help_text="Stored recording, if any"),
}, allow_null=True)


@extend_schema(tags=["typing"], parameters=[OpenApiParameter("q", str, required=True, description="One Arabic word")],
               responses={200: inline_serializer("TypingWordLookup", {"word": serializers.CharField(),
                                                                       "match": WORD_MATCH}), **errors(400)})
class WordLookupView(APIView):
    """Meaning and Bengali pronunciation of a typed word from the academy's own word lists (harakat ignored)."""

    def get(self, request):
        word = (request.query_params.get("q") or "").strip()[:60]
        if not word:
            return error_response("validation_error", 400, message_bn="একটি আরবি শব্দ দিন।")
        return Response({"word": word, "match": lookup(word, request.user)})


class LessonMixin:
    permission_classes = [permissions.AllowAny]
    serializer_class = TypingLessonSerializer
    queryset = TypingLesson.objects.filter(is_active=True)

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        ctx["progress"] = ({p.lesson_id: p for p in TypingProgress.objects.filter(user=user)}
                           if user.is_authenticated else {})
        return ctx


@extend_schema(tags=["typing"])
class LessonListView(LessonMixin, generics.ListAPIView):
    """The 8-level typing course in order, with the signed-in learner's progress on each lesson."""

    pagination_class = None


@extend_schema(tags=["typing"])
class LessonDetailView(LessonMixin, generics.RetrieveAPIView):
    """One typing lesson."""


def _rate(value, minutes):
    return Decimal(value / minutes).quantize(Decimal("0.1"), ROUND_HALF_UP)


def record_session(user, data) -> TypingSession:
    """Save a finished practice. Speed and accuracy are always computed here, never taken from the client."""
    minutes = data["duration_seconds"] / 60
    correct, incorrect = data["correct_characters"], data["incorrect_characters"]
    typed = correct + incorrect
    lesson = data.get("lesson")
    with transaction.atomic():
        session = TypingSession.objects.create(
            user=user, lesson=lesson, mode=data["mode"], started_at=data.get("started_at"),
            duration_seconds=data["duration_seconds"], total_characters=data["total_characters"],
            correct_characters=correct, incorrect_characters=incorrect,
            words_per_minute=_rate(correct / 5, minutes), characters_per_minute=_rate(correct, minutes),
            accuracy=_rate(correct * 100, typed) if typed else Decimal("0"),
            finished=data.get("finished", False), test_minutes=data.get("test_minutes"))
        if lesson:
            progress, _ = TypingProgress.objects.select_for_update().get_or_create(user=user, lesson=lesson)
            progress.attempts += 1
            progress.best_speed = max(progress.best_speed, session.words_per_minute)
            progress.best_accuracy = max(progress.best_accuracy, session.accuracy)
            progress.completed = progress.completed or (session.finished and session.accuracy >= PASS_ACCURACY)
            progress.last_practiced_at = timezone.now()
            progress.save()
        if data.get("letters"):
            add_letter_tallies(user, data["letters"])
        # Typing time counts towards today's goal ("writing"); record_activity also keeps the streak.
        record_activity(user, category="writing", minutes=data["duration_seconds"] / 60)
    return session


def add_letter_tallies(user, letters: dict) -> None:
    stats = {s.character: s for s in TypingLetterStat.objects.select_for_update()
             .filter(user=user, character__in=list(letters))}
    for char, tally in letters.items():
        stat = stats.get(char) or TypingLetterStat(user=user, character=char)
        stat.attempts += tally["attempts"]
        stat.mistakes += tally["mistakes"]
        instead = dict(stat.typed_instead)
        for typed, n in (tally.get("typed_instead") or {}).items():
            instead[typed] = instead.get(typed, 0) + n
        stat.typed_instead = dict(sorted(instead.items(), key=lambda kv: -kv[1])[:10])
        stat.save()


DIFFICULT_MIN_ATTEMPTS = 5
DIFFICULT_MIN_MISTAKES = 2


def difficult_letters(user, limit=5) -> list[dict]:
    names = dict(ArabicLetter.objects.values_list("character", "bengali_pronunciation"))
    rows = []
    for s in TypingLetterStat.objects.filter(user=user, attempts__gte=DIFFICULT_MIN_ATTEMPTS,
                                             mistakes__gte=DIFFICULT_MIN_MISTAKES):
        rows.append({"character": s.character, "name_bn": names.get(s.character, ""), "attempts": s.attempts,
                     "mistakes": s.mistakes, "error_rate": _one(s.mistakes * 100 / s.attempts),
                     "typed_instead": [k for k, _ in sorted(s.typed_instead.items(), key=lambda kv: -kv[1])[:2]]})
    rows.sort(key=lambda r: (-r["error_rate"], -r["mistakes"]))
    return rows[:limit]


@extend_schema(tags=["typing"])
class SessionListCreateView(generics.ListCreateAPIView):
    """The learner's typing sessions (newest first). POST saves one finished practice.

    WPM = (correct characters ÷ 5) per minute; accuracy = correct ÷ (correct + incorrect) × 100.
    """

    serializer_class = TypingSessionSerializer
    queryset = TypingSession.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TypingSession.objects.none()
        qs = TypingSession.objects.filter(user=self.request.user)
        if mode := self.request.query_params.get("mode"):
            qs = qs.filter(mode=mode)
        return qs

    @extend_schema(request=TypingSessionCreateSerializer, responses={201: TypingSessionSerializer, **errors(400)})
    def post(self, request):
        data = TypingSessionCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        session = record_session(request.user, data.validated_data)
        return Response(TypingSessionSerializer(session).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["typing"])
class ProgressListView(generics.ListAPIView):
    """The learner's best result on every lesson practised so far."""

    serializer_class = TypingProgressSerializer
    pagination_class = None
    queryset = TypingProgress.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TypingProgress.objects.none()
        return TypingProgress.objects.filter(user=self.request.user).order_by("lesson__level", "lesson__order")


def _one(value):
    return None if value is None else Decimal(value).quantize(Decimal("0.1"), ROUND_HALF_UP)


@extend_schema(tags=["typing"], responses=TypingStatsSerializer)
class StatsView(APIView):
    """The learner's typing summary: best and recent timed-test results, practice time, lessons completed per
    level, and the last 14 days (for the progress chart)."""

    def get(self, request):
        mine = TypingSession.objects.filter(user=request.user)
        tests = mine.filter(mode=TypingSession.Mode.TEST)
        best = tests.aggregate(wpm=Max("words_per_minute"), acc=Max("accuracy"))
        recent = list(tests[:10])
        last = TypingSession.objects.filter(pk__in=[t.pk for t in recent]).aggregate(
            wpm=Avg("words_per_minute"), acc=Avg("accuracy"))
        lessons = TypingLesson.objects.filter(is_active=True).exclude(target_text="").order_by("level", "order")
        return Response(TypingStatsSerializer({
            "tests_taken": tests.count(), "best_test_wpm": _one(best["wpm"]), "best_test_accuracy": _one(best["acc"]),
            "recent_test_wpm": _one(last["wpm"]), "recent_test_accuracy": _one(last["acc"]),
            "sessions": mine.count(), "practice_minutes": round((mine.aggregate(s=Sum("duration_seconds"))["s"] or 0) / 60),
            "lessons_completed": TypingProgress.objects.filter(user=request.user, completed=True,
                                                               lesson__in=lessons).count(),
            "lessons_total": lessons.count(), "recent_tests": recent,
            "daily": self.daily(mine), "levels": self.levels(request.user, lessons),
            "difficult_letters": difficult_letters(request.user),
        }).data)

    @staticmethod
    def daily(sessions, days=14):
        today = timezone.localdate()
        first = today - timedelta(days=days - 1)
        rows = {r["day"]: r for r in sessions.filter(completed_at__date__gte=first)
                .annotate(day=TruncDate("completed_at")).values("day")
                .annotate(seconds=Sum("duration_seconds"), n=Count("id"), wpm=Max("words_per_minute"),
                          acc=Avg("accuracy"))}
        out = []
        for i in range(days):
            day = first + timedelta(days=i)
            r = rows.get(day)
            out.append({"date": day, "minutes": round((r["seconds"] if r else 0) / 60), "sessions": r["n"] if r else 0,
                        "best_wpm": _one(r["wpm"]) if r else None, "accuracy": _one(r["acc"]) if r else None})
        return out

    @staticmethod
    def levels(user, lessons):
        done = set(TypingProgress.objects.filter(user=user, completed=True).values_list("lesson_id", flat=True))
        out = {}
        for lesson in lessons:
            row = out.setdefault(lesson.level, {"level": lesson.level, "label": lesson.get_level_display(),
                                                "completed": 0, "total": 0})
            row["total"] += 1
            row["completed"] += lesson.pk in done
        return list(out.values())
