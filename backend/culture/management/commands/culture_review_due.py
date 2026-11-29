"""List legal culture topics whose official source must be (re-)checked. Suitable for a daily cron job."""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from culture.models import CulturalTopic


class Command(BaseCommand):
    help = "Show legal topics that were never checked, are overdue, or fall due within --within days."

    def add_arguments(self, parser):
        parser.add_argument("--within", type=int, default=14, help="Also list topics due within N days (default 14)")
        parser.add_argument("--fail", action="store_true", help="Exit with an error when anything is unverified or overdue")

    def handle(self, *args, within=14, fail=False, **opts):
        today = timezone.localdate()
        soon = today + timedelta(days=within)
        problems = 0
        for t in CulturalTopic.objects.filter(kind=CulturalTopic.Kind.LEGAL).order_by("slug"):
            status, due = t.review_status, t.review_due_on
            if status == CulturalTopic.ReviewStatus.UNVERIFIED:
                problems += 1
                self.stdout.write(f"UNVERIFIED  {t.slug}  source: {t.source_url or '(none)'}")
            elif status == CulturalTopic.ReviewStatus.REVIEW_DUE:
                problems += 1
                self.stdout.write(f"OVERDUE     {t.slug}  due {due}  source: {t.source_url}")
            elif due and due <= soon:
                self.stdout.write(f"DUE SOON    {t.slug}  due {due}")
        if problems == 0:
            self.stdout.write(self.style.SUCCESS("All legal topics are verified."))
        elif fail:
            raise CommandError(f"{problems} legal topic(s) need checking against the official source")
