from rest_framework import permissions


class IsAdminOrReadOnly(permissions.BasePermission):
    """Shared curriculum content: any signed-in learner reads; authors (teachers and content roles) write
    drafts; only publishers (content manager, admin) change or delete what is already published."""

    message = "এই কাজের অনুমতি আপনার নেই।"

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(request.user, "can_author", False)

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        if getattr(user, "can_publish", False):
            return True
        if request.method == "DELETE":
            self.message = "মুছতে পারেন কেবল কনটেন্ট ম্যানেজার বা অ্যাডমিন।"
            return False
        status = getattr(obj, "status", None)
        if status is None and hasattr(obj, "lesson"):
            status = getattr(obj.lesson, "status", None)  # lesson blocks follow their lesson
        if status in ("published", "archived"):
            self.message = "প্রকাশিত কনটেন্ট বদলাতে পারেন কেবল কনটেন্ট ম্যানেজার বা অ্যাডমিন।"
            return False
        return True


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
