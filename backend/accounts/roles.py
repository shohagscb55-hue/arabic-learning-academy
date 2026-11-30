"""Granting and revoking roles. Django's is_staff / is_superuser flags follow the roles automatically."""
from django.db import transaction

from .models import ADMIN_ROLES, AUTHOR_ROLES, Role, UserRole


class RoleError(Exception):
    pass


def sync_flags(user) -> None:
    roles = set(UserRole.objects.filter(user=user).values_list("role", flat=True))
    is_staff = bool(roles & AUTHOR_ROLES)  # teachers use the admin too, without publishing rights
    is_superuser = Role.SUPER_ADMIN in roles
    if (user.is_staff, user.is_superuser) != (is_staff, is_superuser):
        user.is_staff, user.is_superuser = is_staff, is_superuser
        user.save(update_fields=["is_staff", "is_superuser"])
    user.__dict__.pop("_roles_cache", None)


def check_can_change(actor, role: str) -> None:
    if not actor.has_role(*ADMIN_ROLES):
        raise RoleError("শুধু অ্যাডমিন রোল পরিবর্তন করতে পারেন।")
    if role in ADMIN_ROLES and not actor.has_role(Role.SUPER_ADMIN):
        raise RoleError("অ্যাডমিন বা সুপার অ্যাডমিন রোল শুধু সুপার অ্যাডমিন দিতে বা সরাতে পারেন।")


@transaction.atomic
def grant(user, role: str, *, actor=None) -> bool:
    if role not in Role.values:
        raise RoleError(f"Unknown role: {role}")
    if actor is not None:
        check_can_change(actor, role)
    _, created = UserRole.objects.get_or_create(user=user, role=role, defaults={"granted_by": actor})
    sync_flags(user)
    return created


@transaction.atomic
def revoke(user, role: str, *, actor=None) -> bool:
    if actor is not None:
        check_can_change(actor, role)
    if role == Role.SUPER_ADMIN:
        others = UserRole.objects.filter(role=Role.SUPER_ADMIN).exclude(user=user).select_for_update()
        if not others.exists():
            raise RoleError("শেষ সুপার অ্যাডমিনের রোল সরানো যাবে না।")
    deleted, _ = UserRole.objects.filter(user=user, role=role).delete()
    sync_flags(user)
    return bool(deleted)
