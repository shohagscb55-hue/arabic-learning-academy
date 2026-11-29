"""Textbook metadata and learner-owned page uploads.

Copyright note: Book / BookVolume store bibliographic facts only. Textbook lessons are references
entered by the learner (``courses.Lesson.source_reference``) plus page images the learner uploads
(``LessonPageUpload``, visible only to the uploader).
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models

from core.models import Level, TimeStampedModel


class Book(TimeStampedModel):
    class Series(models.TextChoices):
        MADINAH = "madinah", "Madinah Arabic Course"
        BAYNA_YADAYK = "bayna_yadayk", "Al-Arabiyyah Bayna Yadayk"
        OTHER = "other", "Other"

    series = models.CharField(max_length=20, choices=Series.choices, db_index=True)
    slug = models.SlugField(max_length=80, unique=True)
    title_en = models.CharField(max_length=200)
    title_ar = models.CharField(max_length=200)
    title_bn = models.CharField(max_length=200)
    authors = models.CharField(max_length=300, blank=True)
    publisher = models.CharField(max_length=200, blank=True)
    description_bn = models.TextField(blank=True)
    copyright_note_bn = models.TextField(blank=True)

    class Meta:
        ordering = ["series", "title_en"]

    def __str__(self):
        return self.title_en


class BookEdition(TimeStampedModel):
    """A specific printed edition. Its table of contents is only trusted after an admin verified it
    against the physical book (toc_verified_at); nothing here is filled in from memory."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="editions")
    name = models.CharField(max_length=120, help_text="e.g. '2nd edition' or 'Unspecified edition'")
    publisher = models.CharField(max_length=200, blank=True)
    year = models.PositiveSmallIntegerField(null=True, blank=True)
    isbn = models.CharField(max_length=20, blank=True)
    language = models.CharField(max_length=8, default="ar")
    notes = models.TextField(blank=True)
    toc_verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                        related_name="+")
    toc_verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["book", "-year", "name"]
        constraints = [models.UniqueConstraint(fields=["book", "name"], name="uniq_edition_name_per_book")]

    @property
    def toc_verified(self) -> bool:
        return self.toc_verified_at is not None

    def __str__(self):
        return f"{self.book.title_en} – {self.name}"


class BookVolume(TimeStampedModel):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="volumes")
    edition = models.ForeignKey(BookEdition, null=True, blank=True, on_delete=models.SET_NULL, related_name="volumes")
    number = models.PositiveSmallIntegerField()
    part = models.PositiveSmallIntegerField(null=True, blank=True)
    title_en = models.CharField(max_length=200)
    title_bn = models.CharField(max_length=200)
    edition_label = models.CharField(max_length=120, blank=True, help_text="Free-text edition note, e.g. printed year.")
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER)

    class Meta:
        ordering = ["book", "number", "part"]
        constraints = [models.UniqueConstraint(fields=["book", "number", "part"], name="uniq_book_volume_part")]

    def __str__(self):
        return f"{self.book.title_en} – {self.title_en}"


class TocEntry(TimeStampedModel):
    """One lesson in a textbook volume's table of contents, typed in by an admin from the printed book.

    Entries come from a CSV the admin fills in (``manage.py import_toc``) or from the admin/API.
    They count as trustworthy only once the edition's TOC is verified (BookEdition.toc_verified_at).
    """

    volume = models.ForeignKey(BookVolume, on_delete=models.CASCADE, related_name="toc_entries")
    number = models.PositiveSmallIntegerField(help_text="Lesson number as printed in the book.")
    title_ar = models.CharField(max_length=200, blank=True, help_text="Title exactly as printed (Arabic).")
    title_bn = models.CharField(max_length=200, blank=True)
    page_start = models.PositiveSmallIntegerField(null=True, blank=True)
    page_end = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["volume", "number"]
        constraints = [
            models.UniqueConstraint(fields=["volume", "number"], name="uniq_toc_number_per_volume"),
            models.CheckConstraint(condition=models.Q(page_end__isnull=True) | models.Q(page_start__isnull=True)
                                   | models.Q(page_end__gte=models.F("page_start")), name="toc_pages_ordered"),
        ]

    @property
    def verified(self) -> bool:
        edition = self.volume.edition
        return bool(edition and edition.toc_verified_at)

    def reference(self) -> str:
        """e.g. 'Book 1, Lesson 3 (pp. 12-18)', stored on learners' reference lessons."""
        pages = ""
        if self.page_start:
            if self.page_end and self.page_end != self.page_start:
                pages = f" (pp. {self.page_start}–{self.page_end})"
            else:
                pages = f" (p. {self.page_start})"
        return f"{self.volume.title_en}, Lesson {self.number}{pages}"

    def __str__(self):
        return f"{self.volume} – {self.number}"


def _upload_to(instance, filename):
    return f"lesson_pages/user_{instance.user_id}/{filename}"


class LessonPageUpload(TimeStampedModel):
    """A page of a legally owned textbook, uploaded by the learner for their own study."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="page_uploads")
    lesson = models.ForeignKey("courses.Lesson", on_delete=models.CASCADE, related_name="page_uploads")
    image = models.FileField(upload_to=_upload_to, validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])])
    page_number = models.PositiveIntegerField(null=True, blank=True)
    note_bn = models.TextField(blank=True)
    ownership_confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["lesson", "page_number", "id"]

    def clean(self):
        if not self.ownership_confirmed:
            raise ValidationError("Confirm that you legally own this book.")
