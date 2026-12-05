"""Text-to-speech providers. Keys come from the server environment only.

Audio is generated once (management command / background job) and stored as AudioResource files;
it is never synthesised per page view, so provider credits are spent a single time per text.
"""
import json
import logging
import urllib.error
import urllib.request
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


# Plans that include a commercial licence according to ElevenLabs' published plans. Verify against
# the current terms before relying on this for the public site.
ELEVENLABS_COMMERCIAL_PLANS = {"starter", "creator", "pro", "scale", "business", "enterprise"}


class ElevenLabsProvider(BaseTTSProvider):
    name = "elevenlabs"
    URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"

    def __init__(self, *, api_key: str | None = None, voice_id: str | None = None, model_id: str | None = None,
                 plan: str | None = None):
        self.api_key = api_key if api_key is not None else settings.ELEVENLABS_API_KEY
        if not self.api_key:
            raise TTSError("ELEVENLABS_API_KEY is not set.")
        self.voice_id = voice_id or settings.ELEVENLABS_VOICE_ID
        self.model_id = model_id or settings.ELEVENLABS_MODEL_ID
        self.plan = (plan or settings.ELEVENLABS_PLAN).lower()

    @property
    def commercial(self) -> bool:
        return self.plan in ELEVENLABS_COMMERCIAL_PLANS

    def synthesize(self, text: str) -> SynthesisResult:
        text = (text or "").strip()
        if not text:
            raise TTSError("Empty text.")
        req = urllib.request.Request(
            self.URL.format(voice_id=self.voice_id),
            data=json.dumps({"text": text, "model_id": self.model_id}).encode("utf-8"),
            method="POST",
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed https host
                audio = resp.read()
                cost = resp.headers.get("character-cost")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            logger.warning("ElevenLabs HTTP %s: %s", exc.code, detail)
            raise TTSError(f"ElevenLabs returned {exc.code}: {detail}", status=exc.code,
                           retryable=exc.code in (429, 500, 502, 503, 504)) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise TTSError(f"ElevenLabs unreachable: {exc}", retryable=True) from exc
        if not audio:
            raise TTSError("ElevenLabs returned no audio.")
        characters = int(cost) if cost and cost.isdigit() else len(text)
        if self.commercial:
            note = f"Generated with ElevenLabs ({self.plan} plan, commercial licence)."
        else:
            note = "Generated with ElevenLabs free plan — non-commercial use only; attribution required (elevenlabs.io)."
        return SynthesisResult(
            audio=audio, extension="mp3", characters=characters, provider=self.name, voice_id=self.voice_id,
            model_id=self.model_id, commercial_use_allowed=self.commercial,
            attribution="" if self.commercial else "Voice generated with ElevenLabs — elevenlabs.io",
            license_note=note,
        )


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


PROVIDERS = {"elevenlabs": ElevenLabsProvider, "tiny_voca": TinyVocaProvider}


def get_tts_provider(name: str = "elevenlabs", **kwargs) -> BaseTTSProvider:
    try:
        return PROVIDERS[name](**kwargs)
    except KeyError as exc:
        raise TTSError(f"Unknown TTS provider: {name}") from exc
