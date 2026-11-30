"""Speech-to-text on the server, used when the learner's browser has no speech recognition (Firefox, many
Android web views). Providers are tried in the order of settings.STT_PROVIDERS; if none works the client is
told to fall back to the browser (or to typing). Keys come from the server environment only.
"""
import json
import logging
import urllib.error
import urllib.request
import uuid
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


def _multipart(fields: dict[str, str], file_field: str, filename: str, content_type: str, data: bytes):
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
                 f"Content-Type: {content_type}\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


class ElevenLabsSTT:
    """ElevenLabs Speech-to-Text (Scribe). Needs a key with the speech-to-text permission."""

    name = "elevenlabs"
    URL = "https://api.elevenlabs.io/v1/speech-to-text"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key if api_key is not None else settings.ELEVENLABS_API_KEY
        if not self.api_key:
            raise STTError("ELEVENLABS_API_KEY is not set.")

    def transcribe(self, data: bytes, *, filename: str, content_type: str) -> Transcript:
        body, ctype = _multipart({"model_id": settings.ELEVENLABS_STT_MODEL, "language_code": "ara"},
                                 "file", filename, content_type, data)
        req = urllib.request.Request(self.URL, data=body, method="POST",
                                     headers={"xi-api-key": self.api_key, "Content-Type": ctype})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - fixed https host
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
            logger.warning("ElevenLabs STT HTTP %s: %s", exc.code, detail)
            raise STTError(f"ElevenLabs STT returned {exc.code}", status=exc.code,
                           retryable=exc.code in (429, 500, 502, 503, 504)) from exc
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise STTError(f"ElevenLabs STT unreachable: {exc}", retryable=True) from exc
        return Transcript(text=(payload.get("text") or "").strip(), provider=self.name,
                          language=payload.get("language_code", ""))


PROVIDERS = {"elevenlabs": ElevenLabsSTT}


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
