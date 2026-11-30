"""Queue text-to-speech jobs for words / phrases that have no audio from the current provider and voice."""
from django.core.management.base import BaseCommand, CommandError

from audio.jobs import enqueue_pending
from audio.services import KINDS


class Command(BaseCommand):
    help = "Queue TTS jobs (nothing is synthesised here; run_tts_jobs does that within a budget)."

    def add_arguments(self, parser):
        parser.add_argument("--kinds", default="vocabulary,expression", help=f"Comma-separated: {', '.join(KINDS)}")

    def handle(self, *args, kinds, **opts):
        wanted = {k.strip() for k in kinds.split(",") if k.strip()}
        if not wanted <= set(KINDS):
            raise CommandError(f"--kinds accepts: {', '.join(KINDS)}")
        self.stdout.write(self.style.SUCCESS(f"Queued {enqueue_pending(wanted)} job(s)."))
