"""Check learning content for common mistakes (see core/content_validation.py)."""
from django.core.management.base import BaseCommand, CommandError

from core.content_validation import validate_all


class Command(BaseCommand):
    help = "Validate phrases, dialogues, words and culture topics. Exits with an error when errors are found."

    def add_arguments(self, parser):
        parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
        parser.add_argument("--quiet", action="store_true", help="Only print the summary")

    def handle(self, *args, strict=False, quiet=False, **opts):
        issues = validate_all()
        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]
        if not quiet:
            for issue in errors + warnings:
                self.stdout.write(str(issue))
        summary = f"{len(errors)} error(s), {len(warnings)} warning(s)"
        if errors or (strict and warnings):
            raise CommandError(summary)
        self.stdout.write(self.style.SUCCESS(summary))
