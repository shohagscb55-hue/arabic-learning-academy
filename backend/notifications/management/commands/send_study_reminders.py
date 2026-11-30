"""Daily push reminder for learners who have not studied today (run from cron in the evening)."""
from django.core.management.base import BaseCommand

from notifications.push import reminder_devices, send


class Command(BaseCommand):
    help = "Send the daily study reminder to app users who have not studied today."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, dry_run=False, **opts):
        devices = list(reminder_devices())
        if dry_run:
            self.stdout.write(f"Would remind {len(devices)} device(s).")
            return
        counts = send(devices, kind="daily_reminder", title="আজকের আরবি পাঠ বাকি আছে 📚",
                      body="মাত্র ১০ মিনিট — আপনার দিনের ধারা (streak) ধরে রাখুন।", data={"path": "/"})
        self.stdout.write(self.style.SUCCESS(f"Reminders: {counts}"))
