"""Import a table of contents typed from the printed book (CSV from toc_template)."""
from django.core.management.base import BaseCommand, CommandError

from textbooks.models import Book
from textbooks.toc import import_toc


class Command(BaseCommand):
    help = ("Import a book's table of contents from CSV (columns: volume, part, number, title_ar, title_bn, "
            "page_start, page_end). Re-running updates entries; the edition must be verified again afterwards.")

    def add_arguments(self, parser):
        parser.add_argument("book", help="Book slug")
        parser.add_argument("csv_file")
        parser.add_argument("--replace", action="store_true", help="Delete entries of the imported volumes that are not in the file")
        parser.add_argument("--dry-run", action="store_true", help="Only validate")

    def handle(self, *args, book, csv_file, replace=False, dry_run=False, **opts):
        try:
            b = Book.objects.get(slug=book)
        except Book.DoesNotExist:
            raise CommandError(f"No book {book!r}")
        with open(csv_file, encoding="utf-8-sig") as f:
            report = import_toc(b, f.read(), replace=replace, dry_run=dry_run)
        for w in report.warnings:
            self.stdout.write(self.style.WARNING(f"warning: {w}"))
        if not report.ok:
            for e in report.errors:
                self.stderr.write(self.style.ERROR(e))
            raise CommandError(f"{len(report.errors)} error(s); nothing imported")
        if dry_run:
            self.stdout.write(self.style.SUCCESS("Valid. Nothing imported (--dry-run)."))
            return
        self.stdout.write(self.style.SUCCESS(
            f"created {report.created}, updated {report.updated}, removed {report.removed}. "
            "Check the entries against the book, then mark the edition verified (admin or API verify-toc)."))
