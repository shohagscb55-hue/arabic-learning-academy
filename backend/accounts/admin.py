from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, UserProfile, UserRole, VerificationCode


class ProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False


class RoleInline(admin.TabularInline):
    model = UserRole
    fk_name = "user"
    extra = 0
    readonly_fields = ["granted_by", "created_at"]


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [RoleInline, ProfileInline]
    list_display = ["username", "email", "phone", "display_name", "is_staff", "is_active", "date_joined"]
    search_fields = ["username", "email", "phone", "display_name"]
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Learner", {"fields": ("display_name", "phone", "email_verified_at", "phone_verified_at",
                                "deletion_requested_at")}),
    )


@admin.register(VerificationCode)
class VerificationCodeAdmin(admin.ModelAdmin):
    """Read-only: only code hashes are stored."""
    list_display = ["user", "channel", "purpose", "target", "attempts", "expires_at", "used_at", "created_at"]
    readonly_fields = [f.name for f in VerificationCode._meta.fields]

    def has_add_permission(self, request):
        return False
