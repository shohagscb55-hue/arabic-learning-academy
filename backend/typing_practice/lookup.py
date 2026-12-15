"""Find a typed Arabic word among the academy's words and phrases (ignoring harakat)."""
import re

from django.db.models import Q

from core.models import PublishStatus
from courses.models import Lesson
from courses.selectors import visible_lessons_q
from saudi_arabic.models import ArabicExpression
from vocabulary.models import Vocabulary

HARAKAT = re.compile(r"[ً-ٰٟـ]")
ALIFS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا"})


def letters_only(text: str) -> str:
    return HARAKAT.sub("", text or "").strip()


def loose(text: str) -> str:
    """For a second, looser try: alif forms unified and a leading الـ removed."""
    t = letters_only(text).translate(ALIFS)
    return t[2:] if t.startswith("ال") and len(t) > 3 else t


def _row(obj, kind: str, exact: bool) -> dict:
    audio = next((a for a in obj.audio.all() if a.purpose == "main" and a.file), None)
    return {"kind": kind, "id": obj.pk, "arabic": obj.arabic, "pronunciation_bn": obj.pronunciation_bn,
            "meaning_bn": obj.meaning_bn, "register": obj.register, "exact": exact,
            "audio_url": audio.file.url if audio else None}


def lookup(word: str, user) -> dict | None:
    """The best match for one typed word, or None. Exact letters first (harakat ignored), then loose."""
    target = letters_only(word)
    if not target:
        return None
    words = (Vocabulary.objects.filter(Q(lesson__isnull=True) | Q(lesson__in=Lesson.objects.filter(visible_lessons_q(user))))
             .exclude(part_of_speech=Vocabulary.PartOfSpeech.LETTER).prefetch_related("audio"))
    phrases = ArabicExpression.objects.filter(status=PublishStatus.PUBLISHED).prefetch_related("audio")
    candidates = [(v, "vocabulary") for v in words] + [(e, "expression") for e in phrases]
    for obj, kind in candidates:
        if letters_only(obj.arabic) == target:
            return _row(obj, kind, True)
    target_loose = loose(word)
    for obj, kind in candidates:
        if loose(obj.arabic) == target_loose:
            return _row(obj, kind, False)
    return None
