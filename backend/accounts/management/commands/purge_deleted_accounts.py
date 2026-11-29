"""Permanently delete accounts whose deletion was requested more than the grace period ago.

Run daily (cron / Celery beat later):  python manage.py purge_deleted_accounts
Deleting the user cascades to all personal learning data; AuditLog rows keep only a NULL actor.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Erase accounts scheduled for deletion after the grace period."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        cutoff = timezone.now() - timedelta(days=settings.ACCOUNT_DELETION_GRACE_DAYS)
        qs = get_user_model().objects.filter(deletion_requested_at__lte=cutoff, is_active=False)
        count = qs.count()
        if opts["dry_run"]:
            self.stdout.write(f"{count} account(s) would be erased.")
            return
        for user in qs:
            if user.profile.photo:
                user.profile.photo.delete(save=False)
            user.delete()
        self.stdout.write(self.style.SUCCESS(f"Erased {count} account(s)."))
