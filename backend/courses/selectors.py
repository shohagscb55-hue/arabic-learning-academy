"""Query helpers shared by every app that needs to know which lessons a user may see."""
from django.db.models import Q


def visible_lessons_q(user):
    """Shared published lessons plus the learner's own textbook-reference lessons."""
    return Q(created_by__isnull=True, is_published=True) | Q(created_by=user)


def progress_map(user):
    from progress.models import LearningProgress
    return dict(LearningProgress.objects.filter(user=user).values_list("lesson_id", "status"))
