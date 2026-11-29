"""Activity tracking shared by lessons, exercises, AI teacher and audio practice."""
from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from vocabulary.models import SavedWord

from .models import DailyGoal, LearningProgress, LearningStreak, today


def get_today_goal(user) -> DailyGoal:
    goal, _ = DailyGoal.objects.get_or_create(user=user, date=today())
    return goal


def get_streak(user) -> LearningStreak:
    streak, _ = LearningStreak.objects.get_or_create(user=user)
    return streak


@transaction.atomic
def record_activity(user, *, category: str | None = None, minutes: float = 0, words: int = 0, lessons: int = 0,
                    answered: int = 0, correct: int = 0) -> DailyGoal:
    goal = DailyGoal.objects.select_for_update().get(pk=get_today_goal(user).pk)
    if category in DailyGoal.CATEGORIES and minutes > 0:
        goal.minutes_done[category] = round(goal.minutes_done.get(category, 0) + min(minutes, 120), 2)
    goal.words_learned += words
    goal.lessons_completed += lessons
    goal.questions_answered += answered
    goal.questions_correct += correct
    goal.save()
    get_streak(user).record()
    return goal


def mark_lesson(user, lesson, *, status: str, score_percent: int | None = None) -> LearningProgress:
    progress, _ = LearningProgress.objects.get_or_create(user=user, lesson=lesson)
    newly_completed = status == LearningProgress.Status.COMPLETED and progress.status != status
    if progress.status != LearningProgress.Status.COMPLETED:
        progress.status = status
    if score_percent is not None:
        progress.attempts += 1
        progress.best_score_percent = max(progress.best_score_percent, score_percent)
    if newly_completed:
        progress.completed_at = timezone.now()
    progress.last_reviewed_at = timezone.now()
    progress.save()
    if newly_completed:
        record_activity(user, lessons=1)
    return progress


def weak_topics(user, *, days: int = 30, min_answers: int = 3, limit: int = 5) -> list[dict]:
    """Topics where the learner's accuracy is below 70% over recent answers."""
    from examinations.models import QuestionResponse

    since = timezone.now() - timedelta(days=days)
    rows = (QuestionResponse.objects.filter(user=user, created_at__gte=since).exclude(question__topic="")
            .values("question__topic")
            .annotate(total=Count("id"), correct=Count("id", filter=Q(is_correct=True))))
    out = []
    for r in rows:
        if r["total"] >= min_answers:
            acc = round(100 * r["correct"] / r["total"])
            if acc < 70:
                out.append({"topic": r["question__topic"], "accuracy": acc, "answered": r["total"]})
    return sorted(out, key=lambda x: x["accuracy"])[:limit]


def monthly_report(user, year: int, month: int) -> dict:
    from examinations.models import ExamAttempt

    goals = DailyGoal.objects.filter(user=user, date__year=year, date__month=month)
    minutes = defaultdict(float)
    for g in goals:
        for c, m in g.minutes_done.items():
            minutes[c] += m
    attempts = ExamAttempt.objects.filter(user=user, submitted_at__year=year, submitted_at__month=month)
    answered = sum(g.questions_answered for g in goals)
    correct = sum(g.questions_correct for g in goals)
    return {
        "year": year,
        "month": month,
        "active_days": sum(1 for g in goals if g.total_done > 0 or g.questions_answered or g.lessons_completed
                           or g.words_learned),
        "goal_days_completed": sum(1 for g in goals if g.is_complete),
        "minutes_by_category": {c: round(minutes.get(c, 0), 1) for c in DailyGoal.CATEGORIES},
        "total_minutes": round(sum(minutes.values()), 1),
        "lessons_completed": LearningProgress.objects.filter(
            user=user, completed_at__year=year, completed_at__month=month).count(),
        "words_learned": sum(g.words_learned for g in goals),
        "questions_answered": answered,
        "accuracy_percent": round(100 * correct / answered) if answered else None,
        "exams": [{"title_bn": a.exam.title_bn, "percent": a.percent, "passed": a.passed,
                   "date": a.submitted_at.date().isoformat()} for a in attempts.select_related("exam")],
        "weak_topics": weak_topics(user),
        "words_mastered_total": SavedWord.objects.filter(user=user, box__gte=5).count(),
    }
