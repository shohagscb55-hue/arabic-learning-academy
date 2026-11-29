from django.db import migrations


class Migration(migrations.Migration):
    """Module -> Unit (rows and foreign keys preserved)."""

    dependencies = [("courses", "0002_initial")]

    operations = [
        migrations.RenameModel(old_name="Module", new_name="Unit"),
    ]
