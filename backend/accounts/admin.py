from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import LearningProfile, User


class ProfileInline(admin.StackedInline):
    model = LearningProfile
    can_delete = False


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    list_display = ["username", "email", "display_name", "is_staff", "date_joined"]
    fieldsets = BaseUserAdmin.fieldsets + (("Learner", {"fields": ("display_name",)}),)
