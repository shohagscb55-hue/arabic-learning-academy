"""Choosing what to synthesise and storing the result as AudioResource rows."""
import hashlib
import re
from dataclasses import dataclass

from django.core.files.base import ContentFile
from django.db import transaction

from core.models import Register
from saudi_arabic.models import ArabicExpression
from vocabulary.models import Vocabulary

from .models import AudioResource
from .tts import BaseTTSProvider

MAIN, EXAMPLE = AudioResource.Purpose.MAIN, AudioResource.Purpose.EXAMPLE
KINDS = {
    # kind name: (model, owner field on AudioResource, purpose)
    "vocabulary": (Vocabulary, "vocabulary", MAIN),
    "expression": (ArabicExpression, "expression", MAIN),
    "vocabulary_example": (Vocabulary, "vocabulary", EXAMPLE),
    "expression_example": (ArabicExpression, "expression", EXAMPLE),
}


@dataclass
class Item:
    kind: str
    obj: object
    text: str
    dialect: str
    owner_field: str
    purpose: str

    @property
    def label(self) -> str:
        return f"{self.kind}#{self.obj.pk}"


def spoken_text(word: Vocabulary) -> str:
    """Letters are stored as the bare glyph; their Arabic *name* (kept in meaning_en) is what should be spoken."""
    if word.part_of_speech == Vocabulary.PartOfSpeech.LETTER and re.search(r"[ء-ي]", word.meaning_en or ""):
        return word.meaning_en
    return word.arabic  # e.g. بَ whose meaning_en is the Latin "ba"


_DASHES = re.compile(r"\s*[—–]\s*")


def clean_example(text: str) -> str:
    """Dialogue examples look like '— خلصت؟ — تم'. Dashes become pauses so the voice doesn't read them."""
    text = _DASHES.sub("، ", text or "").strip()
    return text.lstrip("،").strip()


def _text_for(kind: str, obj) -> str:
    if kind == "vocabulary":
        return spoken_text(obj)
    if kind == "expression":
        return obj.arabic
    return clean_example(obj.example_arabic)


def pending_items(kinds: set[str], provider: BaseTTSProvider) -> list[Item]:
    """Items that have no audio of this purpose from this provider+voice yet (stable order)."""
    items: list[Item] = []
    done = AudioResource.objects.filter(provider=provider.name, voice_id=getattr(provider, "voice_id", ""))
    for kind in ["vocabulary", "expression", "vocabulary_example", "expression_example"]:
        if kind not in kinds:
            continue
        model, owner, purpose = KINDS[kind]
        have = set(done.filter(purpose=purpose).exclude(**{owner: None}).values_list(f"{owner}_id", flat=True))
        qs = model.objects.exclude(id__in=have)
        if purpose == EXAMPLE:
            qs = qs.exclude(example_arabic="")
        order = ("lesson_id", "order", "id") if model is Vocabulary else ("situation", "order", "id")
        for obj in qs.order_by(*order):
            text = _text_for(kind, obj)
            if text and getattr(provider, "supports", lambda d: True)(obj.register):
                items.append(Item(kind, obj, text, obj.register, owner, purpose))
    return items


def synthesize_and_store(item: Item, provider: BaseTTSProvider) -> AudioResource:
    result = provider.synthesize(item.text)
    # Only part of a file name (not a security use).
    digest = hashlib.sha1(f"{result.voice_id}:{item.text}".encode("utf-8"), usedforsecurity=False).hexdigest()[:12]
    filename = f"tts_{result.provider}_{item.kind}_{item.obj.pk}_{digest}.{result.extension}"
    with transaction.atomic():
        audio = AudioResource(
            purpose=item.purpose,
            source=AudioResource.Source.TTS,
            text=item.text[:500],
            provider=result.provider,
            voice_id=result.voice_id,
            model_id=result.model_id,
            characters=result.characters,
            commercial_use_allowed=result.commercial_use_allowed,
            attribution=result.attribution,
            speaker=f"{result.provider} voice {result.voice_id}",
            dialect=item.dialect if item.dialect in Register.values else Register.FUSHA,
            license_note=result.license_note,
            **{item.owner_field: item.obj},
        )
        audio.file.save(filename, ContentFile(result.audio), save=False)
        audio.save()
    return audio
