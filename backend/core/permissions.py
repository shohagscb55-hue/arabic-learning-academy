from rest_framework import permissions


class IsAdminOrReadOnly(permissions.BasePermission):
    """Shared curriculum content: any signed-in learner reads; only content roles
    (super admin, admin, content manager) write."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(request.user, "can_manage_content", request.user.is_staff)


class IsAdminRole(permissions.BasePermission):
    """Administrative APIs: super admin or admin only. Students never pass."""

    message = "এই কাজের অনুমতি শুধু অ্যাডমিনের আছে।"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "is_admin_role", False))


class IsOwner(permissions.BasePermission):
    """Object-level check for user-owned rows (querysets are also scoped to request.user)."""

    owner_field = "user"

    def has_object_permission(self, request, view, obj):
        return getattr(obj, getattr(view, "owner_field", self.owner_field) + "_id", None) == request.user.id
