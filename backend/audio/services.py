"""Choosing what to synthesise and storing the result as AudioResource rows."""
import hashlib
from dataclasses import dataclass

from django.core.files.base import ContentFile
from django.db import transaction

from core.models import Register
from saudi_arabic.models import ArabicExpression
from vocabulary.models import Vocabulary

from .models import AudioResource
from .tts import BaseTTSProvider


@dataclass
class Item:
    kind: str           # "vocabulary" | "expression"
    obj: object
    text: str
    dialect: str

    @property
    def label(self) -> str:
        return f"{self.kind}#{self.obj.pk}"


def spoken_text(word: Vocabulary) -> str:
    """Letters are stored as the bare glyph; their Arabic *name* (kept in meaning_en) is what should be spoken."""
    if word.part_of_speech == Vocabulary.PartOfSpeech.LETTER and word.meaning_en:
        return word.meaning_en
    return word.arabic


def pending_items(kinds: set[str], provider: BaseTTSProvider) -> list[Item]:
    """Words / expressions that have no main audio from this provider+voice yet (stable order)."""
    items: list[Item] = []
    done = AudioResource.objects.filter(provider=provider.name, voice_id=getattr(provider, "voice_id", ""),
                                        purpose=AudioResource.Purpose.MAIN)
    if "vocabulary" in kinds:
        have = set(done.exclude(vocabulary=None).values_list("vocabulary_id", flat=True))
        for w in Vocabulary.objects.exclude(id__in=have).order_by("lesson_id", "order", "id"):
            items.append(Item("vocabulary", w, spoken_text(w), w.register))
    if "expression" in kinds:
        have = set(done.exclude(expression=None).values_list("expression_id", flat=True))
        for e in ArabicExpression.objects.exclude(id__in=have).order_by("situation", "order", "id"):
            items.append(Item("expression", e, e.arabic, e.register))
    return items


def synthesize_and_store(item: Item, provider: BaseTTSProvider) -> AudioResource:
    result = provider.synthesize(item.text)
    digest = hashlib.sha1(f"{result.voice_id}:{item.text}".encode("utf-8")).hexdigest()[:12]
    filename = f"tts_{result.provider}_{item.kind}_{item.obj.pk}_{digest}.{result.extension}"
    with transaction.atomic():
        audio = AudioResource(
            vocabulary=item.obj if item.kind == "vocabulary" else None,
            expression=item.obj if item.kind == "expression" else None,
            purpose=AudioResource.Purpose.MAIN,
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
        )
        audio.file.save(filename, ContentFile(result.audio), save=False)
        audio.save()
    return audio
