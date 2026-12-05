"""Free, self-hosted speech providers. Each provider says honestly what it supports; nothing is faked.

Only Tiny-Voca Arabic is installed. A3S and SILMA are placeholders until their CPU feasibility is
tested (phase 6): they report "not installed" and refuse to synthesise.
"""
import time

from django.conf import settings

from .engines import tiny_voca


class ProviderUnavailable(Exception):
    pass


class SpeechProvider:
    key = ""
    name = ""
    experimental = False

    def generate_speech(self, text: str, *, speaker_id: int = 0, speed: float = 1.0) -> tiny_voca.SpeechAudio:
        raise ProviderUnavailable(f"{self.name} is not installed")

    def get_available_voices(self) -> list[dict]:
        """Voices the model really has (speaker ids), not what we would like it to have."""
        return []

    def get_supported_dialects(self) -> list[str]:
        return []

    def get_model_status(self) -> dict:
        return {"installed": False, "ready": False, "detail": "not installed"}

    def benchmark_model(self) -> dict:
        raise ProviderUnavailable(f"{self.name} is not installed")


class TinyVocaProvider(SpeechProvider):
    key = "tiny_voca"
    name = "Tiny-Voca Arabic"
    version = tiny_voca.MODEL_VERSION

    @property
    def engine(self):
        return tiny_voca.get_engine()

    def generate_speech(self, text, *, speaker_id=0, speed=1.0):
        try:
            return self.engine.synthesize(text, speed=speed, voice=speaker_id)
        except tiny_voca.ModelMissing as exc:
            raise ProviderUnavailable(str(exc)) from exc

    def get_available_voices(self):
        return [{"speaker_id": 0, "name": "a000"}]  # the model card lists exactly one voice

    def get_supported_dialects(self):
        return ["msa"]

    def get_model_status(self):
        missing = self.engine.missing_files()
        return {"installed": not missing, "ready": not missing, "loaded": self.engine._session is not None,
                "version": self.version, "missing_files": missing,
                "detail": "ready" if not missing else "model files not downloaded"}

    def benchmark_model(self):
        samples = {"word": "كِتَابٌ", "sentence": "ذَهَبَ الطَّالِبُ إِلَى الْمَسْجِدِ بَعْدَ الدَّرْسِ.",
                   "unvowelled": "أنا طالب في الجامعة. أدرس اللغة العربية كل يوم."}
        start = time.perf_counter()
        self.engine.load()
        out = {"load_s": round(time.perf_counter() - start, 3), "threads": self.engine.threads}
        for name, text in samples.items():
            audio = self.generate_speech(text)
            out[name] = {"audio_s": audio.duration_s, "synth_s": audio.seconds, "tashkeel": audio.tashkeel,
                         "rtf": round(audio.seconds / audio.duration_s, 4) if audio.duration_s else None}
        return out


class A3SProvider(SpeechProvider):
    key = "a3s"
    name = "A3S (experimental)"
    experimental = True

    def get_model_status(self):
        return {"installed": False, "ready": False, "detail": "not installed — CPU feasibility is tested in phase 6"}


class SilmaProvider(SpeechProvider):
    key = "silma"
    name = "SILMA TTS (experimental)"
    experimental = True

    def get_model_status(self):
        return {"installed": False, "ready": False,
                "detail": "not installed — needs a CPU test and consented reference voices (phase 6)"}


PROVIDERS = {p.key: p for p in (TinyVocaProvider, A3SProvider, SilmaProvider)}
_instances: dict = {}


def get_provider(key: str) -> SpeechProvider:
    if key not in PROVIDERS:
        raise ProviderUnavailable(f"unknown TTS model: {key}")
    if key not in _instances:
        _instances[key] = PROVIDERS[key]()
    return _instances[key]


def default_provider_key() -> str:
    return settings.TTS_DEFAULT_MODEL
