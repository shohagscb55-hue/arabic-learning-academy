"""Write an empty TOC CSV for a book, to fill in from the printed edition."""
from django.core.management.base import BaseCommand, CommandError

from textbooks.models import Book
from textbooks.toc import template_csv


class Command(BaseCommand):
    help = "Print a CSV template for typing a book's table of contents (import it with import_toc)."

    def add_arguments(self, parser):
        parser.add_argument("book", help="Book slug, e.g. madinah-arabic-course")
        parser.add_argument("-o", "--output", help="File to write (default: stdout)")

    def handle(self, *args, book, output=None, **opts):
        try:
            b = Book.objects.get(slug=book)
        except Book.DoesNotExist:
            raise CommandError(f"No book {book!r}. Books: {', '.join(Book.objects.values_list('slug', flat=True))}")
        text = template_csv(b)
        if output:
            with open(output, "w", encoding="utf-8-sig", newline="") as f:
                f.write(text)
            self.stdout.write(self.style.SUCCESS(f"Template written to {output}"))
        else:
            self.stdout.write(text)
