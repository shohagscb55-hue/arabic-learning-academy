"""User and role management for administrators (/api/admin/...)."""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.audit import audit
from core.exceptions import error_response
from core.permissions import IsAdminRole

from . import roles
from .serializers import AdminUserSerializer, RoleChangeSerializer
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.schema import errors

User = get_user_model()


@extend_schema_view(
    roles=extend_schema(tags=["admin"], request=RoleChangeSerializer, responses={200: AdminUserSerializer, **errors(403)}),
)
@extend_schema(tags=["admin"])
class AdminUserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = User.objects.prefetch_related("role_assignments").order_by("-date_joined")
        q = (self.request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
                           | Q(display_name__icontains=q))
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(role_assignments__role=role)
        return qs

    @action(detail=True, methods=["post", "delete"])
    def roles(self, request, pk=None):
        user = self.get_object()
        ser = RoleChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        role = ser.validated_data["role"]
        try:
            if request.method == "POST":
                changed = roles.grant(user, role, actor=request.user)
            else:
                changed = roles.revoke(user, role, actor=request.user)
        except roles.RoleError as exc:
            return error_response("role_change_forbidden", status.HTTP_403_FORBIDDEN, message_bn=str(exc))
        if changed:
            audit(request, "role.grant" if request.method == "POST" else "role.revoke", target=user, role=role)
        user = self.get_queryset().get(pk=user.pk)
        return Response(AdminUserSerializer(user).data)
