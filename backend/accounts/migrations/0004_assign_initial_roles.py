from django.db import migrations


def assign_roles(apps, schema_editor):
    """Every existing user becomes a student; superusers get super_admin, other staff get admin."""
    User = apps.get_model("accounts", "User")
    UserRole = apps.get_model("accounts", "UserRole")
    for user in User.objects.all():
        roles = {"student"}
        if user.is_superuser:
            roles.add("super_admin")
        elif user.is_staff:
            roles.add("admin")
        for role in roles:
            UserRole.objects.get_or_create(user=user, role=role)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_user_deletion_requested_at_user_email_verified_at_and_more")]

    operations = [migrations.RunPython(assign_roles, migrations.RunPython.noop)]
