import random
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Prefetch, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_response
from courses.models import Lesson
from courses.selectors import visible_lessons_q
from progress.models import LearningProgress
from progress.services import mark_lesson, record_activity, weak_topics

from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view

from core.schema import GRADE_RESULT, errors

from .grading import grade
from .revision import due_reviews, record_response
from .models import Answer, Exam, ExamAttempt, Exercise, Question, QuestionResponse, QuestionReview
from .serializers import (
    RevisionSerializer,
    CheckAnswerSerializer, ExamAttemptSerializer, QuestionPublicSerializer, ExamDetailSerializer, ExamListSerializer, ExerciseSerializer,
    SubmitExamSerializer,
)

PASS_PERCENT = 70
SKILL_TO_CATEGORY = {
    "vocabulary": "vocabulary", "alphabet": "vocabulary", "grammar": "grammar", "reading": "grammar",
    "writing": "grammar", "listening": "listening", "speaking": "speaking", "pronunciation": "speaking",
    "conversation": "speaking", "culture": "revision",
}
MINUTES_PER_QUESTION = 0.75


def _questions_qs():
    return Question.objects.prefetch_related(Prefetch("answers", queryset=Answer.objects.order_by("order", "id")))


def _visible_question_q(user):
    lessons = Lesson.objects.filter(visible_lessons_q(user))
    return Q(exercise__isnull=True) | Q(exercise__lesson__isnull=True) | Q(exercise__lesson__in=lessons)


class ExerciseViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ExerciseSerializer
    filterset_fields = ["lesson", "kind"]
    pagination_class = None

    def get_queryset(self):
        lessons = Lesson.objects.filter(visible_lessons_q(self.request.user))
        from django.conf import settings as dj_settings
        from subscriptions.entitlements import has
        if dj_settings.SUBSCRIPTIONS_ENABLED and not has(self.request.user, "premium_content"):
            lessons = lessons.filter(Q(chapter__unit__course__is_free=True) | Q(created_by__isnull=False))
        return Exercise.objects.filter(Q(lesson__isnull=True) | Q(lesson__in=lessons)).prefetch_related(
            Prefetch("questions", queryset=_questions_qs()))

    @action(detail=True, methods=["post"])
    def finish(self, request, pk=None):
        """Score = latest answer per question in the last 6 hours. Marks the lesson complete at ≥70%."""
        exercise = self.get_object()
        since = timezone.now() - timedelta(hours=6)
        question_ids = list(exercise.questions.values_list("id", flat=True))
        if not question_ids:
            raise ValidationError("এই অনুশীলনে কোনো প্রশ্ন নেই।")
        latest = {}
        for r in QuestionResponse.objects.filter(user=request.user, question_id__in=question_ids,
                                                 attempt__isnull=True, created_at__gte=since).order_by("created_at"):
            latest[r.question_id] = r.is_correct
        correct = sum(1 for qid in question_ids if latest.get(qid))
        percent = round(100 * correct / len(question_ids))
        result = {"correct": correct, "total": len(question_ids), "percent": percent,
                  "unanswered": len([q for q in question_ids if q not in latest]), "passed": percent >= PASS_PERCENT}
        if exercise.lesson_id:
            status_ = LearningProgress.Status.COMPLETED if percent >= PASS_PERCENT else LearningProgress.Status.IN_PROGRESS
            progress = mark_lesson(request.user, exercise.lesson, status=status_, score_percent=percent)
            result["lesson_status"] = progress.status
        result["message_bn"] = ("অভিনন্দন! আপনি পাঠটি সম্পন্ন করেছেন। 🎉" if result["passed"]
                                else f"পাঠ সম্পন্ন করতে কমপক্ষে {PASS_PERCENT}% সঠিক হতে হবে। ভুল প্রশ্নগুলো আবার চেষ্টা করুন।")
        return Response(result)


@extend_schema_view(
    check=extend_schema(tags=["exercises"], request=CheckAnswerSerializer, responses={200: GRADE_RESULT, **errors(400, 404)}),
)
class QuestionViewSet(viewsets.GenericViewSet):
    queryset = Question.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = QuestionPublicSerializer
    def get_queryset(self):
        return _questions_qs().filter(_visible_question_q(self.request.user))

    @action(detail=True, methods=["post"])
    def check(self, request, pk=None):
        """Instant feedback in Bengali for one practice answer."""
        question = self.get_object()
        lesson = question.exercise.lesson if question.exercise_id else None
        if lesson is not None:
            from subscriptions.entitlements import can_open_lesson
            if not can_open_lesson(request.user, lesson):
                return error_response("premium_required", 403, message_bn="এই অনুশীলন প্রিমিয়াম সদস্যদের জন্য।")
        ser = CheckAnswerSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        result = grade(question, **ser.validated_data)
        record_response(request.user, question, is_correct=result.is_correct,
                        response_text=ser.validated_data["response_text"], selected_answer=result.selected_answer)
        record_activity(request.user, category=SKILL_TO_CATEGORY.get(question.skill, "revision"),
                        minutes=MINUTES_PER_QUESTION, answered=1, correct=int(result.is_correct))
        return Response(result.as_dict())


class ExamViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Exam.objects.none()  # for schema generation; get_queryset() scopes per user
    pagination_class = None
    filterset_fields = ["kind"]

    def get_queryset(self):
        qs = Exam.objects.filter(Q(owner__isnull=True) | Q(owner=self.request.user)).annotate(
            question_count=Count("questions", distinct=True))
        if self.action == "retrieve":
            qs = qs.prefetch_related(Prefetch("questions", queryset=_questions_qs()))
        return qs

    def get_serializer_class(self):
        return ExamDetailSerializer if self.action == "retrieve" else ExamListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        rows = (ExamAttempt.objects.filter(user=self.request.user, submitted_at__isnull=False)
                .values("exam_id").annotate(best=Max("score"), max=Max("max_score")))
        ctx["best"] = {r["exam_id"]: round(100 * r["best"] / r["max"]) if r["max"] else 0 for r in rows}
        return ctx

    @action(detail=False, methods=["post"])
    def weekly(self, request):
        """Get or generate this week's examination from recent lessons and weak topics."""
        user = request.user
        week_start = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
        exam = Exam.objects.filter(owner=user, kind=Exam.Kind.WEEKLY, week_start=week_start).first()
        if exam is None:
            exam = self._generate_weekly(user, week_start)
            if exam is None:
                return error_response("not_enough_questions", status.HTTP_409_CONFLICT,
                                      message_bn="সাপ্তাহিক পরীক্ষার জন্য যথেষ্ট প্রশ্ন নেই। আগে কয়েকটি পাঠ শেষ করুন।")
        exam = self.get_queryset().prefetch_related(Prefetch("questions", queryset=_questions_qs())).get(pk=exam.pk)
        return Response(ExamDetailSerializer(exam, context=self.get_serializer_context()).data)

    def _generate_weekly(self, user, week_start):
        visible = _questions_qs().filter(_visible_question_q(user))
        recent_lessons = LearningProgress.objects.filter(
            user=user, updated_at__date__gte=week_start - timedelta(days=7)).values("lesson_id")
        pool = list(visible.filter(exercise__lesson__in=recent_lessons))
        weak = [w["topic"] for w in weak_topics(user)]
        if weak:
            pool += list(visible.filter(topic__in=weak).exclude(id__in=[q.id for q in pool])[:10])
        if len(pool) < 10:
            done = LearningProgress.objects.filter(user=user).values("lesson_id")
            pool += list(visible.filter(exercise__lesson__in=done).exclude(id__in=[q.id for q in pool])[:20])
        if len(pool) < 10:
            pool += list(visible.filter(difficulty__lte=2).exclude(id__in=[q.id for q in pool])[:20])
        if len(pool) < 5:
            return None
        rnd = random.Random(f"{user.id}-{week_start}")
        chosen = rnd.sample(pool, min(20, len(pool)))
        try:
            with transaction.atomic():
                exam = Exam.objects.create(
                    owner=user, kind=Exam.Kind.WEEKLY, week_start=week_start, time_limit_minutes=30,
                    pass_percent=PASS_PERCENT, title_bn=f"সাপ্তাহিক পরীক্ষা — {week_start:%d/%m/%Y}",
                    description_bn="এই সপ্তাহের পাঠ এবং আপনার দুর্বল বিষয়গুলো থেকে প্রশ্ন।")
                exam.questions.set(chosen)
        except IntegrityError:
            exam = Exam.objects.get(owner=user, kind=Exam.Kind.WEEKLY, week_start=week_start)
        return exam

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        exam = self.get_object()
        attempt = ExamAttempt.objects.create(user=request.user, exam=exam,
                                             max_score=sum(q.points for q in exam.questions.all()))
        return Response(ExamAttemptSerializer(attempt).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    submit=extend_schema(tags=["exams"], request=SubmitExamSerializer, responses={200: ExamAttemptSerializer, **errors(400)}),
)
@extend_schema(tags=["exams"])
class ExamAttemptViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = ExamAttempt.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = ExamAttemptSerializer
    filterset_fields = ["exam"]

    def get_queryset(self):
        return ExamAttempt.objects.filter(user=self.request.user).select_related("exam")

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        attempt = self.get_object()
        if attempt.submitted_at:
            raise ValidationError("এই পরীক্ষা আগেই জমা দেওয়া হয়েছে।")
        ser = SubmitExamSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        given = {a["question"]: a for a in ser.validated_data["answers"]}
        questions = list(attempt.exam.questions.prefetch_related(
            Prefetch("answers", queryset=Answer.objects.order_by("order", "id"))))

        results, score, correct_n = [], 0, 0
        with transaction.atomic():
            locked = ExamAttempt.objects.select_for_update().get(pk=attempt.pk)
            if locked.submitted_at:
                raise ValidationError("এই পরীক্ষা আগেই জমা দেওয়া হয়েছে।")
            for q in questions:
                a = given.get(q.id, {})
                res = grade(q, response_text=a.get("response_text", ""), answer_id=a.get("answer_id"))
                record_response(request.user, q, attempt=locked, response_text=a.get("response_text") or "",
                                selected_answer=res.selected_answer, is_correct=res.is_correct)
                if res.is_correct:
                    score += q.points
                    correct_n += 1
                results.append({"question": q.id, "prompt_bn": q.prompt_bn, "arabic_text": q.arabic_text,
                                "your_answer": a.get("response_text") or (res.selected_answer.text if res.selected_answer else ""),
                                **res.as_dict()})
            locked.score = score
            locked.max_score = sum(q.points for q in questions)
            locked.submitted_at = timezone.now()
            locked.save()

        limit = attempt.exam.time_limit_minutes
        late = bool(limit and locked.submitted_at - locked.created_at > timedelta(minutes=limit + 1))
        record_activity(request.user, category="revision", minutes=len(questions) * MINUTES_PER_QUESTION,
                        answered=len(questions), correct=correct_n)
        data = ExamAttemptSerializer(locked).data
        data.update({"results": results, "late": late,
                     "message_bn": "অভিনন্দন! আপনি পাস করেছেন। 🎉" if locked.passed
                     else "এবার পাস হয়নি। ব্যাখ্যাগুলো পড়ে আবার চেষ্টা করুন — আপনি পারবেন!"})
        return Response(data)


class RevisionView(APIView):
    """Today's revision: questions answered wrong earlier that are due again, plus due saved words."""

    @extend_schema(tags=["revision"], responses={200: RevisionSerializer},
                   parameters=[OpenApiParameter("limit", int, required=False, description="Questions to return (1-30, default 10)")])
    def get(self, request):
        from vocabulary.models import SavedWord
        try:
            limit = max(1, min(30, int(request.query_params.get("limit", 10))))
        except ValueError:
            limit = 10
        user = request.user
        visible = _visible_question_q(user)
        due = due_reviews(user).filter(**{"question__in": Question.objects.filter(visible)})
        reviews = list(due.select_related("question").prefetch_related(
            Prefetch("question__answers", queryset=Answer.objects.order_by("order", "id")))[:limit])
        upcoming = (QuestionReview.objects.filter(user=user, mastered_at__isnull=True,
                                                  due_date__gt=timezone.localdate())
                    .order_by("due_date").values_list("due_date", flat=True).first())
        data = {
            "due_questions": due.count(),
            "due_words": SavedWord.objects.filter(user=user, due_date__lte=timezone.localdate()).count(),
            "in_revision": QuestionReview.objects.filter(user=user, mastered_at__isnull=True).count(),
            "mastered": QuestionReview.objects.filter(user=user, mastered_at__isnull=False).count(),
            "next_due_date": upcoming,
            "questions": [{"box": r.box, "lapses": r.lapses, "question": r.question} for r in reviews],
            "weak_topics": weak_topics(user),
        }
        return Response(RevisionSerializer(data, context={"request": request}).data)
