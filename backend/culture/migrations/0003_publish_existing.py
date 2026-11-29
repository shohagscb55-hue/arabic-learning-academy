from django.db import migrations
from django.utils import timezone


def publish_existing(apps, schema_editor):
    """Every topic that existed before the editorial workflow was visible to learners: keep it so."""
    now = timezone.now()
    apps.get_model("culture", "CulturalTopic").objects.filter(status="draft").update(status="published", published_at=now)


class Migration(migrations.Migration):
    dependencies = [("culture", "0002_culturaltopic_deleted_at_culturaltopic_published_at_and_more")]
    operations = [migrations.RunPython(publish_existing, migrations.RunPython.noop)]
