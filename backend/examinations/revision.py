"""Revision: questions the learner got wrong come back on a spaced schedule (Leitner boxes).

Every graded answer goes through record_response(), from practice (check) and from exams (submit).
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import QuestionResponse, QuestionReview


def schedule(user, question, *, correct: bool) -> QuestionReview | None:
    today = timezone.localdate()
    now = timezone.now()
    with transaction.atomic():
        review = QuestionReview.objects.select_for_update().filter(user=user, question=question).first()
        if not correct:
            if review is None:
                review = QuestionReview(user=user, question=question)
            review.box = 1
            review.lapses += 1
            review.mastered_at = None
            review.due_date = today + timedelta(days=QuestionReview.INTERVALS[1])
        elif review is None or review.mastered_at is not None:
            return review  # never missed, or already mastered: nothing to schedule
        elif review.due_date <= today:
            if review.box >= max(QuestionReview.INTERVALS):
                review.mastered_at = now
            else:
                review.box += 1
                review.due_date = today + timedelta(days=QuestionReview.INTERVALS[review.box])
        # A correct answer before the due date does not move the card: spacing is what makes it stick.
        review.last_answered_at = now
        review.save()
    return review


def record_response(user, question, *, is_correct: bool, response_text: str = "", selected_answer=None,
                    attempt=None) -> QuestionResponse:
    response = QuestionResponse.objects.create(
        user=user, question=question, attempt=attempt, response_text=(response_text or "")[:1000],
        selected_answer=selected_answer, is_correct=is_correct)
    schedule(user, question, correct=is_correct)
    return response


def due_reviews(user):
    return (QuestionReview.objects.filter(user=user, mastered_at__isnull=True, due_date__lte=timezone.localdate())
            .order_by("box", "due_date", "id"))
