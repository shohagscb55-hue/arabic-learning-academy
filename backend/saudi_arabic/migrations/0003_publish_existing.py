from django.db import migrations
from django.utils import timezone


def publish_existing(apps, schema_editor):
    """Every expression that existed before the editorial workflow was visible to learners: keep it so."""
    now = timezone.now()
    apps.get_model("saudi_arabic", "ArabicExpression").objects.filter(status="draft").update(status="published", published_at=now)


class Migration(migrations.Migration):
    dependencies = [("saudi_arabic", "0002_arabicexpression_deleted_at_and_more")]
    operations = [migrations.RunPython(publish_existing, migrations.RunPython.noop)]
