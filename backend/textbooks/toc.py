"""Table-of-contents tooling: CSV template, validation, import and verification.

An admin types the TOC from the printed book into a CSV (one row per lesson), imports it, checks it
against the book once more and marks the edition verified. Nothing is generated or guessed here.
"""
import csv
import io
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from .models import Book, BookEdition, BookVolume, TocEntry

COLUMNS = ["volume", "part", "number", "title_ar", "title_bn", "page_start", "page_end"]


def template_csv(book: Book) -> str:
    """Header plus one commented example per volume, so the admin sees the volume numbers to use."""
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(COLUMNS)
    for v in book.volumes.order_by("number", "part"):
        w.writerow([f"# {v.number}", v.part or "", "", f"(volume: {v.title_en})", "", "", ""])
    return out.getvalue()


@dataclass
class TocReport:
    created: int = 0
    updated: int = 0
    removed: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _int(value: str, name: str, line: int, report: TocReport, required=False) -> int | None:
    value = (value or "").strip()
    if not value:
        if required:
            report.errors.append(f"line {line}: {name} is required")
        return None
    try:
        n = int(value)
    except ValueError:
        report.errors.append(f"line {line}: {name} must be a whole number, got {value!r}")
        return None
    if n <= 0:
        report.errors.append(f"line {line}: {name} must be positive")
        return None
    return n


def parse(book: Book, text: str) -> tuple[list[tuple[BookVolume, dict]], TocReport]:
    """Validate the CSV. Rows whose first cell starts with '#' are comments."""
    report = TocReport()
    volumes = {(v.number, v.part): v for v in book.volumes.all()}
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    missing = [c for c in ("volume", "number", "title_ar") if c not in (reader.fieldnames or [])]
    if missing:
        report.errors.append(f"missing columns: {', '.join(missing)} (expected {', '.join(COLUMNS)})")
        return [], report
    rows, seen = [], set()
    for line, raw in enumerate(reader, start=2):
        if (raw.get("volume") or "").strip().startswith("#") or not any((v or "").strip() for v in raw.values()):
            continue
        vol_no = _int(raw.get("volume"), "volume", line, report, required=True)
        part = _int(raw.get("part"), "part", line, report)
        number = _int(raw.get("number"), "number", line, report, required=True)
        start = _int(raw.get("page_start"), "page_start", line, report)
        end = _int(raw.get("page_end"), "page_end", line, report)
        title_ar = (raw.get("title_ar") or "").strip()
        if not title_ar:
            report.errors.append(f"line {line}: title_ar (the title as printed) is required")
        if vol_no is None or number is None:
            continue
        volume = volumes.get((vol_no, part))
        if volume is None:
            report.errors.append(f"line {line}: {book.title_en} has no volume {vol_no}" + (f" part {part}" if part else ""))
            continue
        if (volume.id, number) in seen:
            report.errors.append(f"line {line}: lesson {number} appears twice in volume {vol_no}")
            continue
        seen.add((volume.id, number))
        if start and end and end < start:
            report.errors.append(f"line {line}: page_end {end} is before page_start {start}")
        rows.append((volume, {"number": number, "title_ar": title_ar, "title_bn": (raw.get("title_bn") or "").strip(),
                              "page_start": start, "page_end": end}))

    # Within a volume, lessons should run in page order without overlaps.
    by_volume: dict[int, list[dict]] = {}
    for volume, data in rows:
        by_volume.setdefault(volume.id, []).append(data)
    for vol_rows in by_volume.values():
        vol_rows = sorted(vol_rows, key=lambda r: r["number"])
        numbers = [r["number"] for r in vol_rows]
        gaps = sorted(set(range(numbers[0], numbers[-1] + 1)) - set(numbers))
        if gaps:
            report.warnings.append(f"lesson numbers missing: {gaps}")
        for a, b in zip(vol_rows, vol_rows[1:]):
            if a["page_start"] and b["page_start"] and b["page_start"] < (a["page_end"] or a["page_start"]):
                report.warnings.append(f"lesson {b['number']} starts (p. {b['page_start']}) before lesson "
                                       f"{a['number']} ends")
    if not rows and not report.errors:
        report.errors.append("no TOC rows found")
    return rows, report


def import_toc(book: Book, text: str, *, replace: bool = False, dry_run: bool = False) -> TocReport:
    rows, report = parse(book, text)
    if not report.ok or dry_run:
        return report
    with transaction.atomic():
        touched_volumes = set()
        for volume, data in rows:
            number = data.pop("number")
            _, created = TocEntry.objects.update_or_create(volume=volume, number=number, defaults=data)
            report.created += created
            report.updated += not created
            touched_volumes.add(volume.id)
            data["number"] = number
        if replace:
            keep = {(v.id, d["number"]) for v, d in rows}
            for entry in TocEntry.objects.filter(volume_id__in=touched_volumes):
                if (entry.volume_id, entry.number) not in keep:
                    entry.delete()
                    report.removed += 1
        unverify(BookEdition.objects.filter(volumes__id__in=touched_volumes).distinct())
    return report


def unverify(editions) -> None:
    """Any change to a TOC needs a fresh check against the printed book."""
    for edition in editions:
        if edition.toc_verified_at:
            edition.toc_verified_at = None
            edition.toc_verified_by = None
            edition.save(update_fields=["toc_verified_at", "toc_verified_by", "updated_at"])


def verify(edition: BookEdition, user) -> list[str]:
    """Mark verified. Returns problems that prevent verification (empty list = verified)."""
    problems = []
    volumes = list(edition.volumes.all())
    if not volumes:
        problems.append("এই সংস্করণের সাথে কোনো খণ্ড (volume) যুক্ত নেই।")
    for v in volumes:
        if not v.toc_entries.exists():
            problems.append(f"{v.title_en}: সূচিপত্রে কোনো পাঠ নেই।")
    if not problems:
        edition.toc_verified_at = timezone.now()
        edition.toc_verified_by = user
        edition.save(update_fields=["toc_verified_at", "toc_verified_by", "updated_at"])
    return problems
