"""Django-admin permissions derived from roles (no per-user permission rows to maintain).

| role                      | Django admin access                                                          |
|---------------------------|------------------------------------------------------------------------------|
| super_admin               | everything (is_superuser)                                                    |
| admin                     | learning content + users, roles, AI usage, push, audit log (read)            |
| content_manager           | learning content: view, add, change, delete, publish                         |
| teacher                   | learning content: view, add, change of drafts; submit for review; no publish |
| student / premium_student | none                                                                         |

Learners' private data (uploaded book pages, progress, AI conversations) is visible to admins only.
"""
from django.contrib.auth.backends import BaseBackend

CONTENT_APPS = {"courses", "vocabulary", "saudi_arabic", "culture", "textbooks", "examinations", "audio"}
ADMIN_APPS = CONTENT_APPS | {"accounts", "ai_teacher", "notifications", "core", "progress", "youtube", "token_blacklist"}
PRIVATE_MODELS = {"textbooks.lessonpageupload"}  # learners' own book photos
READ_ONLY_FOR_ADMIN = {"core.auditlog"}


def _split(perm: str) -> tuple[str, str, str]:
    app, _, codename = perm.partition(".")
    action, _, model = codename.partition("_")
    return app, action, model


class RolePermissionBackend(BaseBackend):
    def authenticate(self, request, **credentials):
        return None  # permissions only; authentication stays with the default backends

    def has_perm(self, user_obj, perm, obj=None):
        if not (user_obj.is_active and getattr(user_obj, "is_staff", False)):
            return False
        app, action, model = _split(perm)
        label = f"{app}.{model}"
        if user_obj.is_admin_role:
            if label in READ_ONLY_FOR_ADMIN:
                return action == "view"
            return app in ADMIN_APPS
        if app not in CONTENT_APPS or label in PRIVATE_MODELS:
            return False
        if user_obj.can_publish:
            return True
        if user_obj.can_author:
            return action in ("view", "add", "change")
        return False

    def has_module_perms(self, user_obj, app_label):
        if not (user_obj.is_active and getattr(user_obj, "is_staff", False)):
            return False
        if user_obj.is_admin_role:
            return app_label in ADMIN_APPS
        return app_label in CONTENT_APPS and user_obj.can_author
