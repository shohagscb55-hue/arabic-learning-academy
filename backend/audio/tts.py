"""Text-to-speech providers. Only free, self-hosted models: no paid or cloud TTS service is called.

Audio is generated once (management command / TTS worker) and stored as AudioResource files;
it is never synthesised per page view.
"""
import logging
from dataclasses import dataclass

from django.conf import settings

logger = logging.getLogger(__name__)


class TTSError(Exception):
    def __init__(self, message: str, *, status: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.status = status
        self.retryable = retryable


@dataclass
class SynthesisResult:
    audio: bytes
    extension: str
    characters: int
    provider: str
    voice_id: str
    model_id: str
    commercial_use_allowed: bool
    attribution: str
    license_note: str


class BaseTTSProvider:
    name = "base"
    voice_id = ""
    registers: tuple | None = None  # registers (fusha / saudi / both) the voice says correctly; None = all

    @classmethod
    def supports(cls, dialect: str) -> bool:
        return cls.registers is None or dialect in cls.registers

    def synthesize(self, text: str) -> SynthesisResult:
        raise NotImplementedError


class TinyVocaProvider(BaseTTSProvider):
    """Free self-hosted Tiny-Voca Arabic (CPU, arabic_tts app). Modern Standard Arabic only: Saudi-dialect
    items are skipped instead of being read with MSA rules."""

    name = "tiny_voca"
    voice_id = "tiny-voca-a000"
    registers = ("fusha", "both")

    def __init__(self, **kwargs):
        from arabic_tts.engines import tiny_voca
        self.engine = tiny_voca.get_engine()
        self.model_id = tiny_voca.MODEL_VERSION

    def synthesize(self, text: str) -> SynthesisResult:
        from arabic_tts.engines.tiny_voca import EngineError
        text = (text or "").strip()
        if not text:
            raise TTSError("Empty text.")
        try:
            speech = self.engine.synthesize(text)
        except EngineError as exc:
            raise TTSError(str(exc)) from exc
        return SynthesisResult(
            audio=speech.wav, extension="wav", characters=len(text), provider=self.name, voice_id=self.voice_id,
            model_id=self.model_id, commercial_use_allowed=True, attribution="",
            license_note="Generated on our server with Tiny-Voca Arabic (oddadmix, Apache-2.0); "
                         f"vowels: {'lesson text' if speech.tashkeel == 'given' else 'CATT diacritizer'}.",
        )


PROVIDERS = {"tiny_voca": TinyVocaProvider}


def get_tts_provider(name: str | None = None, **kwargs) -> BaseTTSProvider:
    name = name or settings.TTS_PROVIDER
    try:
        return PROVIDERS[name](**kwargs)
    except KeyError as exc:
        raise TTSError(f"Unknown TTS provider: {name}") from exc
