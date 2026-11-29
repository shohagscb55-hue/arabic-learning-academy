from django.db import migrations

LANGUAGES = [
    # code, native name, English name, direction, order
    ("bn", "বাংলা", "Bengali", "ltr", 1),
    ("ar", "العربية", "Arabic", "rtl", 2),
    ("en", "English", "English", "ltr", 3),
]


def seed(apps, schema_editor):
    Language = apps.get_model("core", "Language")
    for code, native, en, direction, order in LANGUAGES:
        Language.objects.update_or_create(code=code, defaults={
            "name_native": native, "name_en": en, "direction": direction, "order": order})


class Migration(migrations.Migration):
    dependencies = [("core", "0002_language")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
