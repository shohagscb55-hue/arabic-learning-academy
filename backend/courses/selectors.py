"""Query helpers shared by every app that needs to know which lessons a user may see."""
from django.db.models import Q

from core.models import PublishStatus


def visible_lessons_q(user, prefix: str = ""):
    """Shared published lessons in published courses, plus the learner's own textbook-reference lessons.
    `prefix` lets other models filter through a relation, e.g. prefix="lesson__"."""
    shared = Q(**{f"{prefix}created_by__isnull": True, f"{prefix}status": PublishStatus.PUBLISHED,
                  f"{prefix}chapter__unit__course__status": PublishStatus.PUBLISHED,
                  f"{prefix}chapter__unit__course__deleted_at__isnull": True})
    own = Q(**{f"{prefix}created_by": user}) if getattr(user, "is_authenticated", False) else Q(pk__in=[])
    return shared | own


def progress_map(user):
    from progress.models import LearningProgress
    return dict(LearningProgress.objects.filter(user=user).values_list("lesson_id", "status"))
