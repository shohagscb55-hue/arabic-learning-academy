"""Speech-to-text on the server, used when the learner's browser has no speech recognition (Firefox, many
Android web views). Providers are tried in the order of settings.STT_PROVIDERS; if none works the client is
told to fall back to the browser (or to typing).
"""
import logging
from dataclasses import dataclass

from django.conf import settings

logger = logging.getLogger(__name__)


class STTError(Exception):
    def __init__(self, message: str, *, retryable: bool = False, status: int | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.status = status


@dataclass
class Transcript:
    text: str
    provider: str
    language: str = ""


# No server speech-to-text provider is installed: learners use the browser's own recognition or type.
# A free self-hosted recogniser (e.g. Whisper on CPU) can be registered here later.
PROVIDERS: dict = {}


def configured_providers() -> list[str]:
    return [p for p in settings.STT_PROVIDERS if p in PROVIDERS]


def transcribe(data: bytes, *, filename: str, content_type: str) -> Transcript:
    """Try each configured provider in turn. Raises STTError (status 503) when none could transcribe."""
    errors = []
    for name in configured_providers():
        try:
            return PROVIDERS[name]().transcribe(data, filename=filename, content_type=content_type)
        except STTError as exc:
            errors.append(f"{name}: {exc}")
    raise STTError("; ".join(errors) or "no speech-to-text provider configured", status=503)
