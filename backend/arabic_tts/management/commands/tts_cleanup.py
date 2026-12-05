"""Delete generated speech nobody has used for TTS_KEEP_DAYS days (run daily from cron)."""
from django.conf import settings
from django.core.management.base import BaseCommand

from arabic_tts.service import cleanup


class Command(BaseCommand):
    help = "Remove unused generated TTS audio and its files."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=None)

    def handle(self, *args, days, **opts):
        removed = cleanup(days or settings.TTS_KEEP_DAYS)
        self.stdout.write(f"removed {removed} generated audio file(s)")
