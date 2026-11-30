"""CMS API for the staff panel: dashboard, review queue, content lists, workflow transitions, preview, history.

Authors (teachers and content roles) use it; transitions are checked against their roles (core/workflow.py).
Editing the content itself happens in the Django admin or the regular content API.
"""
from datetime import timedelta

from django.db.models import Count, Sum
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_response
from core.models import AuditLog, PublishStatus
from core.schema import errors

from .workflow import WorkflowError, allowed_actions, transition


def _registry():
    from courses.models import Course, Lesson
    from culture.models import CulturalTopic
    from saudi_arabic.models import ArabicExpression, Dialogue

    return {
        "course": {"model": Course, "label": "কোর্স", "title": lambda o: o.title_bn, "public": lambda o: f"/bn/courses/{o.slug}",
                   "qs": lambda: Course.all_objects.all()},
        "lesson": {"model": Lesson, "label": "পাঠ", "title": lambda o: o.title_bn, "public": lambda o: f"/bn/lessons/{o.id}",
                   "qs": lambda: Lesson.all_objects.filter(created_by__isnull=True).select_related("chapter__unit__course")},
        "expression": {"model": ArabicExpression, "label": "সৌদি বাক্য", "title": lambda o: f"{o.arabic} — {o.meaning_bn}",
                       "public": lambda o: "/bn/saudi", "qs": lambda: ArabicExpression.all_objects.all()},
        "dialogue": {"model": Dialogue, "label": "কথোপকথন", "title": lambda o: o.title_bn, "public": lambda o: None,
                     "qs": lambda: Dialogue.all_objects.prefetch_related("lines")},
        "culture": {"model": CulturalTopic, "label": "সংস্কৃতি", "title": lambda o: o.title_bn,
                    "public": lambda o: f"/bn/culture/{o.slug}", "qs": lambda: CulturalTopic.all_objects.all()},
    }


class IsAuthor(permissions.BasePermission):
    message = "এই অংশ শুধু শিক্ষক ও কনটেন্ট টিমের জন্য।"

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.can_author)


def _item(kind: str, obj, user, reg) -> dict:
    conf = reg[kind]
    last = (AuditLog.objects.filter(target_type=obj._meta.label_lower, target_id=str(obj.pk), action__startswith="content.")
            .select_related("actor").first())
    return {
        "type": kind, "type_label": conf["label"], "id": obj.pk, "title": conf["title"](obj), "status": obj.status,
        "updated_at": obj.updated_at, "deleted": obj.deleted_at is not None,
        "allowed_actions": allowed_actions(obj, user) if obj.deleted_at is None else [],
        "public_url": conf["public"](obj) if obj.status == "published" else None,
        "last_action": ({"action": last.action.removeprefix("content."), "by": str(last.actor) if last.actor else "",
                         "note": last.changes.get("note", ""), "at": last.created_at} if last else None),
    }


class CmsLastActionSerializer(serializers.Serializer):
    action = serializers.CharField()
    by = serializers.CharField()
    note = serializers.CharField()
    at = serializers.DateTimeField()


class CmsItemSerializer(serializers.Serializer):
    type = serializers.CharField()
    type_label = serializers.CharField()
    id = serializers.IntegerField()
    title = serializers.CharField()
    status = serializers.ChoiceField(choices=PublishStatus.choices)
    updated_at = serializers.DateTimeField()
    deleted = serializers.BooleanField()
    allowed_actions = serializers.ListField(child=serializers.CharField())
    public_url = serializers.CharField(allow_null=True)
    last_action = CmsLastActionSerializer(allow_null=True)


class CmsItemListSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    results = CmsItemSerializer(many=True)


ITEM = CmsItemSerializer


@extend_schema(tags=["cms"], responses={200: CmsItemListSerializer},
               parameters=[OpenApiParameter("type", str, enum=["course", "lesson", "expression", "dialogue", "culture"]),
                           OpenApiParameter("status", str, enum=PublishStatus.values), OpenApiParameter("q", str)])
class ContentListView(APIView):
    """Content of one type (or the review queue across all types with ?status=in_review and no type)."""

    permission_classes = [IsAuthor]

    def get(self, request):
        reg = _registry()
        kind, status, q = request.query_params.get("type"), request.query_params.get("status"), request.query_params.get("q", "")
        if kind and kind not in reg:
            return error_response("validation_error", 400, message_bn="অজানা ধরন।", fields={"type": ["অজানা ধরন।"]})
        items = []
        for k in ([kind] if kind else reg):
            qs = reg[k]["qs"]().filter(deleted_at__isnull=True)
            if status:
                qs = qs.filter(status=status)
            if q:
                field = {"expression": "arabic__icontains"}.get(k, "title_bn__icontains")
                qs = qs.filter(**{field: q})
            items += [_item(k, o, request.user, reg) for o in qs.order_by("-updated_at")[:200]]
        items.sort(key=lambda i: i["updated_at"], reverse=True)
        return Response({"count": len(items), "results": items[:200]})


class TransitionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["submit", "approve", "publish", "reject", "archive", "reopen"])
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000)


@extend_schema(tags=["cms"], request=TransitionSerializer, responses={200: ITEM, **errors(400, 403, 404, 409)})
class TransitionView(APIView):
    permission_classes = [IsAuthor]

    def post(self, request, kind, pk):
        reg = _registry()
        if kind not in reg:
            return error_response("not_found", 404, message_bn="পাওয়া যায়নি।")
        obj = reg[kind]["qs"]().filter(pk=pk, deleted_at__isnull=True).first()
        if obj is None:
            return error_response("not_found", 404, message_bn="পাওয়া যায়নি।")
        ser = TransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            obj = transition(obj, ser.validated_data["action"], request.user, note=ser.validated_data.get("note", ""),
                             request=request)
        except WorkflowError as exc:
            return error_response(exc.code, exc.status, message_bn=exc.message_bn)
        return Response(_item(kind, obj, request.user, reg))


@extend_schema(tags=["cms"], responses={200: inline_serializer("CmsHistory", {
    "action": serializers.CharField(), "by": serializers.CharField(), "from_status": serializers.CharField(),
    "to_status": serializers.CharField(), "note": serializers.CharField(), "at": serializers.DateTimeField()}, many=True)})
class HistoryView(APIView):
    permission_classes = [IsAuthor]

    def get(self, request, kind, pk):
        reg = _registry()
        if kind not in reg:
            return error_response("not_found", 404, message_bn="পাওয়া যায়নি।")
        label = reg[kind]["model"]._meta.label_lower
        rows = AuditLog.objects.filter(target_type=label, target_id=str(pk), action__startswith="content.").select_related("actor")
        return Response([{"action": r.action.removeprefix("content."), "by": str(r.actor) if r.actor else "",
                          "from_status": r.changes.get("before", ""), "to_status": r.changes.get("after", ""),
                          "note": r.changes.get("note", ""), "at": r.created_at} for r in rows.order_by("created_at")])


@extend_schema(tags=["cms"], responses={200: OpenApiTypes.OBJECT})
class PreviewView(APIView):
    """The learner's view of an item in any status, so reviewers see exactly what will be published."""

    permission_classes = [IsAuthor]

    def get(self, request, kind, pk):
        from courses.blocks import blocks_prefetch
        from courses.serializers import LessonDetailSerializer
        from culture.serializers import CulturalTopicSerializer
        from saudi_arabic.serializers import ArabicExpressionSerializer, DialogueSerializer, variants_prefetch

        reg = _registry()
        if kind not in reg:
            return error_response("not_found", 404, message_bn="পাওয়া যায়নি।")
        qs = reg[kind]["qs"]()
        ctx = {"request": request, "lang": "bn", "progress": {}, "preview": True}
        if kind == "lesson":
            qs = qs.prefetch_related("translations", "vocabulary__audio", "expressions__audio", variants_prefetch("expressions__"),
                                     "dialogues__lines", "audio", "exercises__questions", *blocks_prefetch(include_unpublished=True))
            serializer = LessonDetailSerializer
        elif kind == "expression":
            qs, serializer = qs.prefetch_related("audio", "translations", variants_prefetch()), ArabicExpressionSerializer
        elif kind == "dialogue":
            serializer = DialogueSerializer
        elif kind == "culture":
            qs, serializer = qs.prefetch_related("key_phrases__audio"), CulturalTopicSerializer
        else:
            from courses.serializers import CourseListSerializer
            qs, serializer = qs.prefetch_related("translations"), CourseListSerializer
        obj = qs.filter(pk=pk).first()
        if obj is None:
            return error_response("not_found", 404, message_bn="পাওয়া যায়নি।")
        return Response({"type": kind, "status": obj.status, "item": serializer(obj, context=ctx).data})


@extend_schema(tags=["cms"], responses={200: OpenApiTypes.OBJECT})
class DashboardView(APIView):
    """Numbers for the staff panel. Site-wide figures (users, AI cost) only for admins."""

    permission_classes = [IsAuthor]

    def get(self, request):
        reg = _registry()
        content = {}
        for kind, conf in reg.items():
            counts = dict(conf["qs"]().filter(deleted_at__isnull=True).values_list("status").annotate(n=Count("id")))
            content[kind] = {"label": conf["label"], **{s: counts.get(s, 0) for s in PublishStatus.values}}
        data = {"content": content, "review_queue": sum(c["in_review"] for c in content.values())}

        from culture.models import CulturalTopic
        legal = [t for t in CulturalTopic.objects.filter(kind="legal") if t.review_status in ("unverified", "review_due")]
        data["legal_topics_to_check"] = [{"slug": t.slug, "title": t.title_bn, "status": t.review_status} for t in legal]
        from audio.models import TTSJob
        data["tts_jobs"] = dict(TTSJob.objects.values_list("status").annotate(n=Count("id")))

        if request.user.is_admin_role:
            from accounts.models import User
            from ai_teacher.models import AIUsage
            from notifications.models import PushDevice
            today = timezone.localdate()
            data["users"] = {
                "total": User.objects.filter(is_active=True).count(),
                "new_7_days": User.objects.filter(date_joined__date__gte=today - timedelta(days=6)).count(),
                "active_today": User.objects.filter(streak__last_active_date=today).count(),
                "app_installs": PushDevice.objects.filter(active=True).count(),
            }
            data["ai_month_cost_usd"] = str(AIUsage.objects.filter(created_at__date__gte=today.replace(day=1))
                                            .aggregate(s=Sum("cost_usd"))["s"] or 0)
        return Response(data)
