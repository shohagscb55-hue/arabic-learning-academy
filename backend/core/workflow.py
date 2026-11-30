"""Editorial workflow for publishable learning content: draft → in review → published → archived.

| action    | from                | to        | who                                   |
|-----------|---------------------|-----------|---------------------------------------|
| submit    | draft               | in_review | authors (teacher, content roles)      |
| approve   | in_review           | published | publishers (content manager, admins)  |
| publish   | draft, in_review    | published | publishers (direct, e.g. own fixes)   |
| reject    | in_review           | draft     | publishers, a note is required        |
| archive   | published           | archived  | publishers                            |
| reopen    | archived, published | draft     | publishers                            |

Every transition is written to the audit log (`content.<action>`, with from/to and the note), which is
also the item's review history. Publishing triggers the website refresh through the usual save signals.
"""
from django.db import transaction

from core.audit import audit

TRANSITIONS = {
    "submit": ({"draft"}, "in_review", "author"),
    "approve": ({"in_review"}, "published", "publisher"),
    "publish": ({"draft", "in_review"}, "published", "publisher"),
    "reject": ({"in_review"}, "draft", "publisher"),
    "archive": ({"published"}, "archived", "publisher"),
    "reopen": ({"archived", "published"}, "draft", "publisher"),
}


class WorkflowError(Exception):
    def __init__(self, message_bn: str, *, status: int = 400, code: str = "workflow_error"):
        super().__init__(message_bn)
        self.message_bn = message_bn
        self.status = status
        self.code = code


def allowed_actions(obj, user) -> list[str]:
    out = []
    for action, (sources, _, who) in TRANSITIONS.items():
        if obj.status not in sources:
            continue
        if who == "publisher" and not user.can_publish:
            continue
        if who == "author" and not user.can_author:
            continue
        out.append(action)
    return out


@transaction.atomic
def transition(obj, action: str, user, *, note: str = "", request=None):
    if action not in TRANSITIONS:
        raise WorkflowError("অজানা কাজ।")
    sources, target, who = TRANSITIONS[action]
    if (who == "publisher" and not user.can_publish) or (who == "author" and not user.can_author):
        raise WorkflowError("এই কাজের অনুমতি আপনার নেই।", status=403, code="permission_denied")
    locked = type(obj).all_objects.select_for_update().get(pk=obj.pk)
    if locked.status not in sources:
        raise WorkflowError(f"এখনকার অবস্থা ({locked.get_status_display()}) থেকে এটি করা যায় না।", status=409,
                            code="invalid_transition")
    if action == "reject" and not note.strip():
        raise WorkflowError("ফেরত পাঠানোর কারণ লিখুন।", code="note_required")
    before = locked.status
    locked.status = target
    locked.save()
    audit(request, f"content.{action}", actor=user, target=locked, before=before, after=target, note=note.strip()[:1000])
    obj.status = locked.status
    obj.published_at = getattr(locked, "published_at", None)
    return locked
