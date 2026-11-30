"""Operational health for cron: prints every check, exits non-zero when one fails.

    15 * * * *  cd /home/arabic/app/current/backend && .venv/bin/python manage.py ops_check --quiet --mail
"""
from django.core.mail import mail_admins
from django.core.management.base import BaseCommand, CommandError

from core.ops import run_all


class Command(BaseCommand):
    help = "Database, migrations, cache, disk, backup age, TTS failures, legal review, AI budget, error log."

    def add_arguments(self, parser):
        parser.add_argument("--backup-dir", default=None)
        parser.add_argument("--quiet", action="store_true", help="Only print failures")
        parser.add_argument("--mail", action="store_true", help="E-mail ADMINS when something fails")

    def handle(self, *args, backup_dir=None, quiet=False, mail=False, **opts):
        results = run_all(backup_dir=backup_dir)
        failed = [r for r in results if not r[1]]
        for name, ok, detail in results:
            if ok and quiet:
                continue
            self.stdout.write(f"{'OK  ' if ok else 'FAIL'} {name:13} {detail}")
        if failed:
            if mail:
                mail_admins("ops_check: " + ", ".join(n for n, _, _ in failed),
                            "\n".join(f"{n}: {d}" for n, _, d in failed), fail_silently=True)
            raise CommandError(f"{len(failed)} check(s) failed")
        self.stdout.write(self.style.SUCCESS("all checks passed"))
