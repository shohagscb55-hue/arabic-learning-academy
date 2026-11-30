"""Process queued text-to-speech jobs (run from cron, e.g. every 5 minutes)."""
from django.core.management.base import BaseCommand, CommandError

from audio.jobs import run_jobs
from audio.tts import TTSError


class Command(BaseCommand):
    help = "Synthesise queued TTS jobs within a character budget; temporary errors are retried with back-off."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--budget", type=int, default=3000, help="Max characters/credits this run")

    def handle(self, *args, limit, budget, **opts):
        try:
            counts = run_jobs(limit=limit, budget=budget)
        except TTSError as exc:  # e.g. no API key configured
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(f"TTS jobs: {counts}"))
