"""What a learner may use.

| entitlement       | unlocks                                                       |
|-------------------|---------------------------------------------------------------|
| premium_content   | lessons of courses marked is_free = False                     |
| ai_plus           | the premium AI teacher allowance (ai_teacher/usage.py tiers)  |

While SUBSCRIPTIONS_ENABLED is off (the default) everybody has everything, so switching the feature on is a
deliberate decision. Content roles always have everything; a `premium_student` role granted by an admin
(e.g. a scholarship) counts like an active subscription.
"""
from django.conf import settings

ALL = frozenset({"premium_content", "ai_plus"})


def entitlements(user) -> frozenset[str]:
    if not settings.SUBSCRIPTIONS_ENABLED:
        return ALL
    if not getattr(user, "is_authenticated", False):
        return frozenset()
    if user.can_author or user.has_role("premium_student"):
        return ALL
    granted: set[str] = set()
    for sub in user.subscriptions.select_related("plan"):
        if sub.is_entitled:
            granted.update(sub.plan.entitlements)
    return frozenset(granted & ALL)


def has(user, entitlement: str) -> bool:
    return entitlement in entitlements(user)


def can_open_lesson(user, lesson) -> bool:
    """Learners' own reference lessons and free courses are always open."""
    if lesson.created_by_id is not None:
        return True
    course = lesson.chapter.unit.course
    return course.is_free or has(user, "premium_content")
