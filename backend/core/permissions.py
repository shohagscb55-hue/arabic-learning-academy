from rest_framework import permissions


class IsAdminOrReadOnly(permissions.BasePermission):
    """Shared curriculum content: any signed-in learner reads, only staff write."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_staff


class IsOwner(permissions.BasePermission):
    """Object-level check for user-owned rows (querysets are also scoped to request.user)."""

    owner_field = "user"

    def has_object_permission(self, request, view, obj):
        return getattr(obj, getattr(view, "owner_field", self.owner_field) + "_id", None) == request.user.id
