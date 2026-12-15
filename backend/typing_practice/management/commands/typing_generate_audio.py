"""Make the letter audio with our own free Tiny-Voca voice: the name (مِيم), the three short-vowel
syllables (مَ، مِ، مُ) and the example word. Existing files are kept unless --force.

Run once after deploying (it loads the model itself, ≈ 300 MB for a few seconds).
"""
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from arabic_tts.engines import tiny_voca
from typing_practice.models import ArabicLetter

FIELDS = [("audio_file", lambda l: l.letter_name_ar, "name"),
          ("syllables_audio_file", lambda l: l.syllables_text, "syllables"),
          ("example_audio_file", lambda l: l.example_ar, "example")]


class Command(BaseCommand):
    help = "Generate letter-name, syllable and example audio for the typing page (free, self-hosted TTS)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Replace existing files.")
        parser.add_argument("--speed", type=float, default=0.9)

    def handle(self, *args, force, speed, **opts):
        engine = tiny_voca.get_engine()
        try:
            engine.load()
        except tiny_voca.ModelMissing as exc:
            raise CommandError(str(exc))
        made = 0
        for letter in ArabicLetter.objects.exclude(kind=ArabicLetter.Kind.DIACRITIC):
            changed = False
            for field, text_of, label in FIELDS:
                text, current = text_of(letter), getattr(letter, field)
                if not text or (current and not force):
                    continue
                speech = engine.synthesize(text, speed=speed, tashkeel="given")  # our own, checked vowels
                if current:
                    current.delete(save=False)
                code = f"{ord(letter.character[0]):04x}"
                getattr(letter, field).save(f"letter-{code}-{label}.wav", ContentFile(speech.wav), save=False)
                self.stdout.write(f"{letter.character} {label}: {text} ({speech.duration_s}s, {speech.tashkeel})")
                made += 1
                changed = True
            if changed:
                letter.audio_source = f"Generated with {tiny_voca.MODEL_VERSION} (Apache-2.0) on our server"
                letter.save()
        self.stdout.write(self.style.SUCCESS(f"{made} audio file(s) made"))
