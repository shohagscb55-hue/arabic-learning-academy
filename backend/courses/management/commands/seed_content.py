"""Load the original starter curriculum from content/starter/*.json (idempotent; never deletes learner history).

The content itself lives in data files, not in code. Edit it in the admin, then `export_content` to refresh
the files, or edit the files and run this command again.
"""
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Import the starter content (same as: import_content content/starter)."

    def handle(self, *args, **opts):
        call_command("import_content", str(Path(settings.BASE_DIR) / "content" / "starter"), stdout=self.stdout)
