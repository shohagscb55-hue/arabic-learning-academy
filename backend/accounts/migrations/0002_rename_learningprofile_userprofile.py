from django.conf import settings
from django.db import migrations


class Migration(migrations.Migration):
    """Rename LearningProfile -> UserProfile (keeps the existing rows)."""

    dependencies = [
        ("accounts", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameModel(old_name="LearningProfile", new_name="UserProfile"),
    ]
