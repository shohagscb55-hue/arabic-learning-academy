"""Write all shared content to JSON files (see courses/content_io.py)."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from courses.content_io import export_all


class Command(BaseCommand):
    help = "Export shared learning content to JSON files (default: content/starter)."

    def add_arguments(self, parser):
        parser.add_argument("directory", nargs="?", default=str(Path(settings.BASE_DIR) / "content" / "starter"))

    def handle(self, *args, directory, **opts):
        files = export_all(Path(directory))
        self.stdout.write(self.style.SUCCESS(f"Wrote {len(files)} files to {directory}"))
