"""Automatic checks for learning content (run by `manage.py validate_content` and the test suite).

They catch the mistakes that slip into hand-written content: Arabic typed in the Bengali pronunciation
field, Latin letters in Arabic text, an example without its translation, a Saudi phrase without its Saudi
form, a dialogue with one speaker, a regional variant pointing at the wrong phrase, a legal topic without an
official source, situations with too few phrases. They cannot judge whether a dialect form is natural:
that still needs a native speaker (see docs/CONTENT.md).
"""
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from django.utils import timezone

ARABIC = re.compile(r"[؀-ۿ]")
BENGALI = re.compile(r"[ঀ-৿]")
LATIN = re.compile(r"[A-Za-z]")

MIN_PHRASES_PER_SITUATION = 4
# Official Saudi government portals accepted as sources for legal topics.
OFFICIAL_DOMAINS = ("gov.sa", "absher.sa")


@dataclass(frozen=True)
class Issue:
    severity: str  # "error" | "warning"
    where: str     # e.g. "phrase greetings/كَيْفَك؟"
    field: str
    message: str

    def __str__(self):
        return f"{self.severity.upper():7} {self.where} [{self.field}] {self.message}"


class _Collector:
    def __init__(self, where: str):
        self.where = where
        self.issues: list[Issue] = []

    def error(self, field, message):
        self.issues.append(Issue("error", self.where, field, message))

    def warning(self, field, message):
        self.issues.append(Issue("warning", self.where, field, message))

    def arabic(self, field, value, required=True):
        if not value:
            if required:
                self.error(field, "missing")
            return
        if not ARABIC.search(value):
            self.error(field, "must contain Arabic script")
        if LATIN.search(value):
            self.error(field, "Latin letters in Arabic text")

    def bengali(self, field, value, required=True, allow_arabic=False):
        if not value:
            if required:
                self.error(field, "missing")
            return
        if not BENGALI.search(value):
            self.error(field, "must be written in Bengali script")
        if not allow_arabic and ARABIC.search(value):
            self.error(field, "Arabic script in a Bengali field")


def check_expression(e) -> list[Issue]:
    from saudi_arabic.models import Region, variant_problems
    c = _Collector(f"phrase {e.situation}/{e.arabic}")
    c.arabic("arabic", e.arabic)
    c.bengali("pronunciation_bn", e.pronunciation_bn)
    c.bengali("meaning_bn", e.meaning_bn)
    if e.meaning_en and (BENGALI.search(e.meaning_en) or ARABIC.search(e.meaning_en)):
        c.error("meaning_en", "English meaning contains Bengali or Arabic script")
    if not e.meaning_en:
        c.warning("meaning_en", "no English meaning (shown on the English site)")
    # Equivalents may carry a short Bengali note in brackets, e.g. "(মহিলাকে: كَيْفِك؟)".
    for field in ("fusha_equivalent", "saudi_equivalent"):
        value = getattr(e, field)
        if value and (not ARABIC.search(value) or LATIN.search(value)):
            c.error(field, "must be Arabic (no Latin letters)")
    if e.register in ("saudi", "both") and not e.saudi_equivalent:
        c.error("saudi_equivalent", f"a '{e.register}' phrase needs its Saudi form")
    if e.register in ("fusha", "both") and not e.fusha_equivalent:
        c.error("fusha_equivalent", f"a '{e.register}' phrase needs its Fusha form")
    if e.register == "saudi" and not e.fusha_equivalent:
        c.warning("fusha_equivalent", "learners also need the Fusha form of a Saudi phrase")
    if e.example_arabic:
        c.arabic("example_arabic", e.example_arabic)
        c.bengali("example_bn", e.example_bn)
        c.bengali("example_pronunciation_bn", e.example_pronunciation_bn)
    if e.usage_note_bn:
        c.bengali("usage_note_bn", e.usage_note_bn, allow_arabic=True)
    if e.region not in Region.values:
        c.error("region", f"unknown region {e.region!r}")
    if e.variant_of_id:
        for field, message in variant_problems(e.variant_of, situation=e.situation, region=e.region, pk=e.pk).items():
            c.error(field, message)
    return c.issues


def check_dialogue(d) -> list[Issue]:
    c = _Collector(f"dialogue {d.slug}")
    c.bengali("title_bn", d.title_bn, allow_arabic=True)
    lines = list(d.lines.order_by("order", "id"))
    if len(lines) < 2:
        c.error("lines", "a dialogue needs at least two lines")
    if len({line.speaker_bn for line in lines}) < 2:
        c.error("lines", "a dialogue needs at least two speakers")
    if d.register in ("saudi", "both") and not d.situation:
        c.error("situation", "Saudi dialogues must name their situation")
    for line in lines:
        lc = _Collector(f"dialogue {d.slug} line {line.order}")
        lc.bengali("speaker_bn", line.speaker_bn)
        lc.arabic("arabic", line.arabic)
        lc.bengali("pronunciation_bn", line.pronunciation_bn)
        lc.bengali("meaning_bn", line.meaning_bn)
        c.issues += lc.issues
    return c.issues


def check_vocabulary(w) -> list[Issue]:
    c = _Collector(f"word {w.arabic}")
    c.arabic("arabic", w.arabic)
    c.bengali("pronunciation_bn", w.pronunciation_bn)
    c.bengali("meaning_bn", w.meaning_bn, allow_arabic=True)
    if w.example_arabic:
        c.arabic("example_arabic", w.example_arabic)
        c.bengali("example_bn", w.example_bn, allow_arabic=True)
    return c.issues


def is_official(url: str) -> bool:
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(host == d or host.endswith("." + d) for d in OFFICIAL_DOMAINS)


def check_topic(t) -> list[Issue]:
    c = _Collector(f"culture {t.slug}")
    c.bengali("body_bn", t.body_bn, allow_arabic=True)
    if t.kind == t.Kind.LEGAL:
        if not is_official(t.source_url):
            c.error("source_url", f"legal topics must cite an official https source ({', '.join(OFFICIAL_DOMAINS)})")
        if not t.source_name:
            c.error("source_name", "name the official source")
        if t.source_checked_on and t.source_checked_on > timezone.localdate():
            c.error("source_checked_on", "date is in the future")
        if not t.source_checked_on:
            c.warning("source_checked_on", "source never checked: shown to learners as unverified")
        elif t.review_status == t.ReviewStatus.REVIEW_DUE:
            c.warning("source_checked_on", f"re-check overdue since {t.review_due_on}")
    elif t.category == t.Category.LAWS:
        c.error("kind", "topics in the 'laws' category must be legal topics with an official source")
    return c.issues


def check_coverage() -> list[Issue]:
    from saudi_arabic.models import ArabicExpression
    issues = []
    for value, label in ArabicExpression.Situation.choices:
        n = ArabicExpression.objects.filter(situation=value, status="published", variant_of__isnull=True).count()
        if n < MIN_PHRASES_PER_SITUATION:
            issues.append(Issue("error", f"situation {value}", "phrases",
                                f"{label}: {n} published phrases, at least {MIN_PHRASES_PER_SITUATION} needed"))
    return issues


def validate_all() -> list[Issue]:
    from culture.models import CulturalTopic
    from saudi_arabic.models import ArabicExpression, Dialogue
    from vocabulary.models import Vocabulary

    issues: list[Issue] = []
    for e in ArabicExpression.objects.select_related("variant_of"):
        issues += check_expression(e)
    for d in Dialogue.objects.prefetch_related("lines"):
        issues += check_dialogue(d)
    for w in Vocabulary.objects.filter(lesson__created_by__isnull=True):
        issues += check_vocabulary(w)
    for t in CulturalTopic.objects.all():
        issues += check_topic(t)
    issues += check_coverage()
    return issues
