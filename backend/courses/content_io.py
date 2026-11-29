"""Export / import shared learning content as JSON files (no content lives in Python code).

File set (see content/starter/manifest.json):
  books.json            books, editions, volumes (bibliographic facts only; TOCs are entered by admins)
  course-<slug>.json    one course: units → chapters → lessons with words, phrases, dialogues, exercises, blocks
  culture.json          culture topics (key phrases referenced by situation + Arabic)
  extras.json           phrases / dialogues that belong to no lesson

Natural keys make imports idempotent: re-importing updates rows in place, so learner history (progress,
saved words, answers) and generated audio (linked by foreign key) are kept. Nothing is deleted except
the parts that only exist inside one row: answer options, dialogue lines and lesson blocks are replaced
when they differ. Translation rows for languages other than Bengali are carried in `translations`.
"""
import datetime
import json
from pathlib import Path

from django.db import transaction

from culture.models import CulturalTopic
from examinations.models import Answer, Exercise, Question
from saudi_arabic.models import ArabicExpression, Dialogue, DialogueLine
from textbooks.models import Book, BookEdition, BookVolume
from vocabulary.models import Vocabulary

from .models import Chapter, Course, Lesson, LessonBlock, Unit

FORMAT = "arabic-academy-content/1"
NOTE = ("Original learning content written for this app. It contains no text or audio from the Madinah "
        "Arabic Course or Al-Arabiyyah Bayna Yadayk; textbook tables of contents are entered by admins from "
        "the printed books and are not part of these files.")

BOOK = ["series", "slug", "title_en", "title_ar", "title_bn", "authors", "publisher", "description_bn",
        "copyright_note_bn"]
EDITION = ["name", "publisher", "year", "isbn", "language", "notes"]
VOLUME = ["number", "part", "title_en", "title_bn", "edition_label", "level"]
COURSE = ["slug", "track", "title_bn", "title_ar", "title_en", "description_bn", "description_en", "level", "order",
          "is_free", "status"]
UNIT = ["slug", "title_bn", "title_ar", "title_en", "description_bn", "order"]
CHAPTER = ["slug", "title_bn", "title_ar", "title_en", "description_bn", "order", "source_page_range",
           "textbook_verified"]
LESSON = ["slug", "title_bn", "title_ar", "title_en", "skill", "topic", "order", "estimated_minutes",
          "explanation_bn", "explanation_en", "status", "source_reference"]
WORD = ["arabic", "pronunciation_bn", "meaning_bn", "meaning_en", "part_of_speech", "gender", "plural_arabic", "root",
        "register", "example_arabic", "example_bn", "topic", "level", "order"]
PHRASE = ["situation", "arabic", "register", "region", "pronunciation_bn", "meaning_bn", "meaning_en",
          "example_arabic", "example_pronunciation_bn", "example_bn", "fusha_equivalent", "saudi_equivalent",
          "usage_note_bn", "level", "order", "status"]
DIALOGUE = ["slug", "title_bn", "title_ar", "situation", "register", "region", "level", "order", "status"]
LINE = ["order", "speaker_bn", "arabic", "pronunciation_bn", "meaning_bn", "meaning_en"]
EXERCISE = ["order", "title_bn", "instructions_bn", "kind"]
QUESTION = ["order", "kind", "prompt_bn", "arabic_text", "audio_text", "explanation_bn", "topic", "skill",
            "difficulty", "points"]
ANSWER = ["text", "is_correct", "feedback_bn"]
BLOCK = ["kind", "title_bn", "title_en", "body_bn", "body_en"]
TOPIC = ["slug", "kind", "category", "title_bn", "title_ar", "title_en", "body_bn", "source_name", "source_url",
         "source_checked_on", "review_interval_days", "order", "status"]


# ---------------------------------------------------------------------------------------------- export
def _plain(obj, names):
    out = {}
    for n in names:
        v = getattr(obj, n)
        out[n] = v.isoformat() if isinstance(v, (datetime.date, datetime.datetime)) else v
    return out


def _translations(obj, parent_fk: str):
    rows = []
    for t in sorted(obj.translations.all(), key=lambda t: t.language):
        if t.language == "bn":
            continue  # always mirrored from the *_bn columns
        data = {f.name: getattr(t, f.name) for f in t._meta.concrete_fields
                if f.name not in ("id", parent_fk, "created_at", "updated_at")}
        rows.append(data)
    return rows


def _with_translations(obj, names, parent_fk):
    data = _plain(obj, names)
    tr = _translations(obj, parent_fk)
    if tr:
        data["translations"] = tr
    return data


def _volume_ref(volume):
    return None if volume is None else {"book": volume.book.slug, "number": volume.number, "part": volume.part}


def _phrase_ref(e):
    return {"situation": e.situation, "arabic": e.arabic}


def export_phrase(e):
    data = _with_translations(e, PHRASE, "expression")
    if e.variant_of_id:
        data["variant_of"] = _phrase_ref(e.variant_of)
    return data


def _lesson_path(lesson):
    ch = lesson.chapter
    return f"{ch.unit.course.slug}/{ch.unit.slug}/{ch.slug}/{lesson.slug}"


def export_dialogue(d):
    data = _plain(d, DIALOGUE)
    data["lines"] = [_plain(line, LINE) for line in d.lines.order_by("order", "id")]
    return data


def export_block(b):
    data = _with_translations(b, BLOCK, "block")
    if b.vocabulary.exists():
        data["vocabulary"] = [w.arabic for w in b.vocabulary.order_by("order", "id")]
    if b.expressions.exists():
        data["expressions"] = [_phrase_ref(e) for e in b.expressions.order_by("order", "id")]
    if b.dialogue_id:
        data["dialogue"] = b.dialogue.slug
    if b.exercise_id:
        data["exercise"] = b.exercise.order
    if b.review_lessons.exists():
        data["review_lessons"] = [_lesson_path(lsn) for lsn in b.review_lessons.order_by("order", "id")]
    if b.audio_id:
        data["audio_note"] = "audio blocks are not exported; re-attach the recording in the admin"
    return data


def export_lesson(lesson):
    data = _with_translations(lesson, LESSON, "lesson")
    data["book_volume"] = _volume_ref(lesson.book_volume)
    data["vocabulary"] = [_with_translations(w, WORD, "vocabulary") for w in lesson.vocabulary.order_by("order", "id")]
    data["expressions"] = [export_phrase(e)
                           for e in ArabicExpression.all_objects.filter(lesson=lesson, deleted_at__isnull=True).order_by("order", "id")]
    data["dialogues"] = [export_dialogue(d) for d in Dialogue.all_objects.filter(lesson=lesson, deleted_at__isnull=True).order_by("order", "id")]
    data["exercises"] = []
    for ex in lesson.exercises.order_by("order", "id"):
        e = _plain(ex, EXERCISE)
        e["questions"] = []
        for q in ex.questions.order_by("order", "id"):
            qd = _plain(q, QUESTION)
            qd["answers"] = [_plain(a, ANSWER) for a in q.answers.order_by("order", "id")]
            e["questions"].append(qd)
        data["exercises"].append(e)
    data["blocks"] = [export_block(b) for b in lesson.blocks.order_by("order", "id")]
    return data


def export_course(course):
    data = _with_translations(course, COURSE, "course")
    data["book"] = course.book.slug if course.book_id else None
    data["units"] = []
    for unit in course.units.order_by("order", "id"):
        u = _plain(unit, UNIT)
        u["chapters"] = []
        for ch in unit.chapters.order_by("order", "id"):
            c = _plain(ch, CHAPTER)
            c["book_volume"] = _volume_ref(ch.book_volume)
            c["lessons"] = [export_lesson(lsn) for lsn in
                            Lesson.all_objects.filter(chapter=ch, created_by__isnull=True, deleted_at__isnull=True).order_by("order", "id")]
            u["chapters"].append(c)
        data["units"].append(u)
    return data


def export_books():
    books = []
    for book in Book.objects.order_by("series", "slug"):
        b = _plain(book, BOOK)
        b["editions"] = [_plain(e, EDITION) for e in book.editions.order_by("name")]
        b["volumes"] = [{**_plain(v, VOLUME), "edition": v.edition.name if v.edition_id else None}
                        for v in book.volumes.order_by("number", "part")]
        books.append(b)
    return books


def export_culture():
    out = []
    for t in CulturalTopic.all_objects.filter(deleted_at__isnull=True).order_by("category", "order", "slug"):
        d = _with_translations(t, TOPIC, "topic")
        d["key_phrases"] = [_phrase_ref(e) for e in t.key_phrases.order_by("situation", "arabic")]
        out.append(d)
    return out


def export_all(directory: Path) -> list[str]:
    directory.mkdir(parents=True, exist_ok=True)
    files = {"books.json": {"books": export_books()}}
    for course in Course.all_objects.filter(deleted_at__isnull=True).order_by("order", "slug"):
        files[f"course-{course.slug}.json"] = {"course": export_course(course)}
    files["extras.json"] = {
        "expressions": [export_phrase(e)
                        for e in ArabicExpression.all_objects.filter(lesson__isnull=True, deleted_at__isnull=True).order_by("situation", "order", "id")],
        "dialogues": [export_dialogue(d) for d in Dialogue.all_objects.filter(lesson__isnull=True, deleted_at__isnull=True).order_by("order", "slug")],
    }
    files["culture.json"] = {"topics": export_culture()}
    for name, payload in files.items():
        _write(directory / name, {"format": FORMAT, **payload})
    _write(directory / "manifest.json", {"format": FORMAT, "note": NOTE, "files": list(files)})
    return list(files)


def _write(path: Path, data):
    # Always LF, whatever the OS, so exports diff cleanly (see .gitattributes).
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------------------------- import
class ContentError(Exception):
    pass


def _split(data: dict, names):
    return {n: data[n] for n in names if n in data}


def _apply_translations(obj, rows, parent_fk):
    for row in rows or []:
        row = dict(row)
        lang = row.pop("language")
        obj.translations.model.objects.update_or_create(**{parent_fk: obj, "language": lang}, defaults=row)


class Importer:
    def __init__(self):
        self.counts = {"courses": 0, "lessons": 0, "vocabulary": 0, "expressions": 0, "dialogues": 0,
                       "questions": 0, "blocks": 0, "topics": 0, "books": 0}
        self.pending_blocks: list[tuple[Lesson, list]] = []
        self.pending_variants: list[tuple[ArabicExpression, dict | None]] = []

    # -- helpers
    def volume(self, ref):
        if not ref:
            return None
        try:
            return BookVolume.objects.get(book__slug=ref["book"], number=ref["number"], part=ref.get("part"))
        except BookVolume.DoesNotExist:
            raise ContentError(f"unknown book volume {ref}")

    def phrase(self, ref):
        e = ArabicExpression.all_objects.filter(situation=ref["situation"], arabic=ref["arabic"]).first()
        if e is None:
            raise ContentError(f"unknown phrase {ref}")
        return e

    def dialogue(self, data, lesson=None):
        d, _ = Dialogue.all_objects.update_or_create(slug=data["slug"], defaults={**_split(data, DIALOGUE), "lesson": lesson})
        wanted = [_split(line, LINE) for line in data.get("lines", [])]
        if [_plain(x, LINE) for x in d.lines.order_by("order", "id")] != wanted:
            d.lines.all().delete()
            DialogueLine.objects.bulk_create([DialogueLine(dialogue=d, **w) for w in wanted])
        self.counts["dialogues"] += 1
        return d

    def expression(self, data, lesson=None):
        e, _ = ArabicExpression.all_objects.update_or_create(
            situation=data["situation"], arabic=data["arabic"], defaults={**_split(data, PHRASE), "lesson": lesson})
        _apply_translations(e, data.get("translations"), "expression")
        self.pending_variants.append((e, data.get("variant_of")))
        self.counts["expressions"] += 1
        return e

    def variants(self):
        from saudi_arabic.models import variant_problems
        for e, ref in self.pending_variants:
            base = self.phrase(ref) if ref else None
            if base is not None:
                problems = variant_problems(base, situation=e.situation, region=e.region, pk=e.pk)
                if problems:
                    raise ContentError(f"phrase {e.situation}/{e.arabic}: {problems}")
            if e.variant_of_id != (base.pk if base else None):
                e.variant_of = base
                e.save(update_fields=["variant_of"])

    # -- sections
    def books(self, payload):
        for b in payload["books"]:
            book, _ = Book.objects.update_or_create(slug=b["slug"], defaults=_split(b, BOOK))
            editions = {}
            for e in b.get("editions", []):
                editions[e["name"]], _ = BookEdition.objects.update_or_create(book=book, name=e["name"], defaults=_split(e, EDITION))
            for v in b.get("volumes", []):
                BookVolume.objects.update_or_create(
                    book=book, number=v["number"], part=v.get("part"),
                    defaults={**_split(v, VOLUME), "edition": editions.get(v.get("edition"))})
            self.counts["books"] += 1

    def course(self, payload):
        c = payload["course"]
        book = Book.objects.filter(slug=c["book"]).first() if c.get("book") else None
        if c.get("book") and book is None:
            raise ContentError(f"course {c['slug']}: unknown book {c['book']}")
        course, _ = Course.all_objects.update_or_create(slug=c["slug"], defaults={**_split(c, COURSE), "book": book})
        _apply_translations(course, c.get("translations"), "course")
        self.counts["courses"] += 1
        for u in c.get("units", []):
            unit, _ = Unit.objects.update_or_create(course=course, slug=u["slug"], defaults=_split(u, UNIT))
            for ch in u.get("chapters", []):
                chapter, _ = Chapter.objects.update_or_create(
                    unit=unit, slug=ch["slug"], defaults={**_split(ch, CHAPTER), "book_volume": self.volume(ch.get("book_volume"))})
                for lsn in ch.get("lessons", []):
                    self.lesson(chapter, lsn)

    def lesson(self, chapter, data):
        lesson, _ = Lesson.all_objects.update_or_create(
            chapter=chapter, slug=data["slug"],
            defaults={**_split(data, LESSON), "book_volume": self.volume(data.get("book_volume")), "created_by": None})
        _apply_translations(lesson, data.get("translations"), "lesson")
        self.counts["lessons"] += 1
        for w in data.get("vocabulary", []):
            word, _ = Vocabulary.objects.update_or_create(lesson=lesson, arabic=w["arabic"], defaults=_split(w, WORD))
            _apply_translations(word, w.get("translations"), "vocabulary")
            self.counts["vocabulary"] += 1
        for e in data.get("expressions", []):
            self.expression(e, lesson)
        for d in data.get("dialogues", []):
            self.dialogue(d, lesson)
        for ex in data.get("exercises", []):
            exercise, _ = Exercise.objects.update_or_create(lesson=lesson, order=ex["order"], defaults=_split(ex, EXERCISE))
            for q in ex.get("questions", []):
                question, _ = Question.objects.update_or_create(exercise=exercise, order=q["order"], defaults=_split(q, QUESTION))
                wanted = [_split(a, ANSWER) for a in q.get("answers", [])]
                if [_plain(a, ANSWER) for a in question.answers.order_by("order", "id")] != wanted:
                    question.answers.all().delete()
                    Answer.objects.bulk_create([Answer(question=question, order=i, **a) for i, a in enumerate(wanted)])
                self.counts["questions"] += 1
        # Blocks may point at lessons imported later (revision), so they are resolved at the end.
        self.pending_blocks.append((lesson, data.get("blocks", [])))

    def resolve_lesson(self, path):
        course, unit, chapter, slug = path.split("/")
        lesson = Lesson.all_objects.filter(chapter__unit__course__slug=course, chapter__unit__slug=unit,
                                           chapter__slug=chapter, slug=slug, created_by__isnull=True).first()
        if lesson is None:
            raise ContentError(f"unknown lesson {path}")
        return lesson

    def blocks(self):
        for lesson, wanted in self.pending_blocks:
            current = [export_block(b) for b in lesson.blocks.order_by("order", "id")]
            if current == [{k: v for k, v in b.items() if k != "audio_note"} for b in wanted]:
                self.counts["blocks"] += len(wanted)
                continue
            lesson.blocks.all().delete()
            for order, b in enumerate(wanted):
                block = LessonBlock.objects.create(lesson=lesson, order=order, **_split(b, BLOCK))
                if b.get("dialogue"):
                    block.dialogue = Dialogue.all_objects.get(slug=b["dialogue"])
                if "exercise" in b:
                    block.exercise = lesson.exercises.get(order=b["exercise"])
                if block.dialogue_id or block.exercise_id:
                    block.save(update_fields=["dialogue", "exercise"])
                if b.get("vocabulary"):
                    words = {w.arabic: w for w in lesson.vocabulary.all()}
                    missing = [a for a in b["vocabulary"] if a not in words]
                    if missing:
                        raise ContentError(f"lesson {_lesson_path(lesson)}: block words not in lesson: {missing}")
                    block.vocabulary.set([words[a] for a in b["vocabulary"]])
                if b.get("expressions"):
                    block.expressions.set([self.phrase(r) for r in b["expressions"]])
                if b.get("review_lessons"):
                    block.review_lessons.set([self.resolve_lesson(p) for p in b["review_lessons"]])
                _apply_translations(block, b.get("translations"), "block")
                self.counts["blocks"] += 1

    def extras(self, payload):
        for e in payload.get("expressions", []):
            self.expression(e, None)
        for d in payload.get("dialogues", []):
            self.dialogue(d, None)

    def culture(self, payload):
        for t in payload.get("topics", []):
            topic, _ = CulturalTopic.all_objects.update_or_create(slug=t["slug"], defaults=_split(t, TOPIC))
            _apply_translations(topic, t.get("translations"), "topic")
            topic.key_phrases.set([self.phrase(r) for r in t.get("key_phrases", [])])
            self.counts["topics"] += 1


def import_all(directory: Path) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("format") != FORMAT:
        raise ContentError(f"unsupported format {manifest.get('format')!r} (expected {FORMAT})")
    importer = Importer()
    with transaction.atomic():
        payloads = [(name, json.loads((directory / name).read_text(encoding="utf-8"))) for name in manifest["files"]]
        for name, payload in payloads:
            if "books" in payload:
                importer.books(payload)
        for name, payload in payloads:
            if "course" in payload:
                importer.course(payload)
        for name, payload in payloads:
            if "expressions" in payload or "dialogues" in payload:
                importer.extras(payload)
        importer.variants()
        importer.blocks()
        for name, payload in payloads:
            if "topics" in payload:
                importer.culture(payload)
    return importer.counts
