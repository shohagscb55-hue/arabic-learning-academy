"""Import shared learning content from JSON files (idempotent)."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from courses.content_io import ContentError, import_all


class Command(BaseCommand):
    help = "Import learning content from a directory with manifest.json (default: content/starter). Safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("directory", nargs="?", default=str(Path(settings.BASE_DIR) / "content" / "starter"))

    def handle(self, *args, directory, **opts):
        try:
            counts = import_all(Path(directory))
        except (ContentError, FileNotFoundError, KeyError) as exc:
            raise CommandError(f"Import failed, nothing changed: {exc}")
        self.stdout.write(self.style.SUCCESS(f"Imported: {counts}"))
