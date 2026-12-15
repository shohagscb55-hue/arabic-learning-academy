"""Tiny-Voca Arabic on the CPU (onnxruntime), one voice, Modern Standard Arabic only.

Pipeline: numbers → words, then phonemes. Text that is already vowelled (lesson text) keeps its own tashkeel;
unvowelled text is vowelled by the CATT diacritizer first (it makes mistakes, see docs/TTS_BENCHMARK.md).
The model and CATT are loaded once per process (the TTS worker), never inside a web request.
"""
import functools
import hashlib
import io
import re
import threading
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

MODEL_REPO = "oddadmix/tiny-voca-arabic"
MODEL_REVISION = "a0123ed20dacf837d3fbfe686523bf563f4c5d84"
MODEL_VERSION = f"tiny-voca-arabic@{MODEL_REVISION[:7]}"
SAMPLE_RATE = 24000

# Files below TTS_MODEL_DIR, where they come from and their sha256 (checked before loading).
FILES = {
    "tiny-voca-arabic/model.onnx": (
        f"https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REVISION}/onnx/model.onnx",
        "1eb04ad05ec96808eac3cb761ddb7fc0e17edb636deb3263ccb13d99f725ab8f"),
    "catt/encoder.onnx": (
        "https://github.com/abjadai/catt/releases/download/v2/ed_model_onnx.zip#encoder.onnx",
        "988a91ec817bc50a7857a9851a5edd80d6a4c2f594b7ba6fea615b4ebe336590"),
    "catt/decoder.onnx": (
        "https://github.com/abjadai/catt/releases/download/v2/ed_model_onnx.zip#decoder.onnx",
        "9ab419f6e48b25f81e08e64479fc1caa6921a88dbba9932a901fc64ce8cf1240"),
}

MAX_CHUNK_CHARS = 280  # longer sentences are split at commas / spaces; chunks are joined with a short pause
PAUSE_S = 0.25


class EngineError(Exception):
    pass


class ModelMissing(EngineError):
    pass


@dataclass
class SpeechAudio:
    wav: bytes
    duration_s: float
    tashkeel: str            # "given" (the text's own vowels) or "catt" (added by the diacritizer)
    diacritized: list = field(default_factory=list)
    seconds: float = 0.0     # synthesis time


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def is_vowelled(text: str) -> bool:
    """True when the text carries its own tashkeel (≥ 60 % of the letters have a mark), as lesson text does."""
    from .tiny_voca_ar import arabic_frontend as af
    letters = sum(1 for c in text if "ء" <= c <= "ي")
    marks = sum(1 for c in text if c in af.MARKS)
    return letters > 0 and marks >= 0.6 * letters


def chunks(text: str) -> list[str]:
    """Sentences (at . ؟ ! and new lines); over-long ones are cut at commas, then at spaces."""
    out = []
    for sentence in re.split(r"(?<=[.؟?!])\s+|\n+", text):
        sentence = sentence.strip()
        while len(sentence) > MAX_CHUNK_CHARS:
            cut = max(sentence.rfind("،", 0, MAX_CHUNK_CHARS), sentence.rfind(",", 0, MAX_CHUNK_CHARS))
            if cut < MAX_CHUNK_CHARS // 3:
                cut = sentence.rfind(" ", 0, MAX_CHUNK_CHARS)
            if cut <= 0:
                cut = MAX_CHUNK_CHARS
            out.append(sentence[: cut + 1].strip())
            sentence = sentence[cut + 1:].strip()
        if sentence:
            out.append(sentence)
    return out


def to_wav(samples) -> bytes:
    import numpy as np
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class TinyVocaEngine:
    def __init__(self, model_dir: Path, threads: int = 1):
        self.model_dir = Path(model_dir)
        self.threads = max(1, threads)
        self._session = None
        self._catt = None
        self._lock = threading.Lock()
        self.loaded_at = None

    # ---- loading -------------------------------------------------------------------------------------------
    def path(self, name: str) -> Path:
        return self.model_dir / name

    def missing_files(self) -> list[str]:
        return [name for name in FILES if not self.path(name).is_file()]

    def verify(self) -> list[str]:
        """Names of files that are missing or whose checksum is wrong."""
        return [name for name, (_, digest) in FILES.items()
                if not self.path(name).is_file() or sha256_file(self.path(name)) != digest]

    def _options(self):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = self.threads  # 1 is fastest on the 2-vCPU server and leaves a core free
        so.inter_op_num_threads = 1
        return so

    def load(self):
        if self._session is not None:
            return
        with self._lock:
            if self._session is not None:
                return
            bad = self.verify()
            if bad:
                raise ModelMissing(f"model files missing or changed: {', '.join(bad)} "
                                   "(run `manage.py tts_download_models`)")
            import onnxruntime as ort
            self._session = ort.InferenceSession(str(self.path("tiny-voca-arabic/model.onnx")), self._options(),
                                                 providers=["CPUExecutionProvider"])
            self.loaded_at = time.time()

    def _diacritizer(self):
        if self._catt is None:
            with self._lock:
                if self._catt is None:
                    import onnxruntime as ort
                    from catt_tashkeel import CATTEncoderDecoder
                    options = self._options

                    class CATT(CATTEncoderDecoder):
                        def _load_onnx_sessions(self, encoder_path, decoder_path):  # CPU, limited threads
                            self.encoder_session = ort.InferenceSession(encoder_path, options(),
                                                                        providers=["CPUExecutionProvider"])
                            self.decoder_session = ort.InferenceSession(decoder_path, options(),
                                                                        providers=["CPUExecutionProvider"])

                    self._catt = CATT(encoder_path=str(self.path("catt/encoder.onnx")),
                                      decoder_path=str(self.path("catt/decoder.onnx")))
        return self._catt

    @functools.lru_cache(maxsize=4096)  # noqa: B019 - one engine per process; phrases repeat a lot
    def _catt_phrase(self, phrase: str) -> str:
        return self._diacritizer().do_tashkeel_batch([phrase], batch_size=1, verbose=False)[0]

    # ---- synthesis -----------------------------------------------------------------------------------------
    def phonemes(self, text: str, mode: str):
        """(ids, stress, diacritized phrases) for one chunk. mode: "given" or "catt"."""
        from .tiny_voca_ar import arabic_frontend as af
        from .tiny_voca_ar import text as T
        parts = [p for p, _ in af.split_phrases(text)]
        if not parts:
            raise T.NothingToPronounce("nothing to pronounce")
        diacritized = parts if mode == "given" else [self._catt_phrase(p) for p in parts]
        res = af.phonemize(text, diacritized)
        symbols, stress = [], []
        for x in res.phones:  # same token building as tiny_voca_ar.text.phonemize
            if x.p == "^":
                s = T.BOS
            elif x.p == "$":
                s = T.EOS
            elif x.p == " ":
                s = T.SP
            elif x.word < 0:
                s = T._PUNCT_MAP.get(x.p, ",")
            else:
                s = x.p
            if s in T.PUNCTUATION and symbols and symbols[-1] in T.PUNCTUATION:
                continue
            if s in T.PUNCTUATION and symbols and symbols[-1] == T.SP:
                symbols.pop()
                stress.pop()
            symbols.append(s)
            stress.append(x.stress)
        if not any(s in T.PHONE_SET for s in symbols):
            raise T.NothingToPronounce("nothing to pronounce")
        return [T.SYMBOL_TO_ID[s] for s in symbols], stress, list(res.phrases)

    def synthesize(self, text: str, *, speed: float = 1.0, voice: int = 0, tashkeel: str = "auto") -> SpeechAudio:
        """tashkeel: "auto" (own vowels if the text is vowelled, else CATT), or force "given" / "catt"."""
        import numpy as np

        from .tiny_voca_ar.numbers import expand_numbers
        from .tiny_voca_ar.text import NothingToPronounce
        self.load()
        start = time.perf_counter()
        mode = tashkeel if tashkeel in ("given", "catt") else ("given" if is_vowelled(text) else "catt")
        pieces, diacritized = [], []
        one = lambda v: np.array([v], dtype=np.float32)  # noqa: E731
        for chunk in chunks(expand_numbers(text)):
            try:
                ids, stress, dia = self.phonemes(chunk, mode)
            except NothingToPronounce:
                continue
            audio, _ = self._session.run(None, {
                "tokens": np.array([ids], dtype=np.int64), "stress": np.array([stress], dtype=np.int64),
                "voice": np.array([voice], dtype=np.int64), "speed": one(speed), "pitch_shift": one(0.0),
                "pitch_range": one(1.0)})
            if pieces:
                pieces.append(np.zeros(int(SAMPLE_RATE * PAUSE_S), dtype=np.float32))
            pieces.append(audio[0].astype(np.float32))
            diacritized += dia
        if not pieces:
            raise EngineError("the text has no Arabic word to pronounce")
        samples = np.concatenate(pieces)
        return SpeechAudio(wav=to_wav(samples), duration_s=round(len(samples) / SAMPLE_RATE, 2), tashkeel=mode,
                           diacritized=diacritized, seconds=round(time.perf_counter() - start, 3))


_engine = None


def get_engine() -> TinyVocaEngine:
    """The process-wide engine (the model stays in memory after the first use)."""
    global _engine
    if _engine is None:
        from django.conf import settings
        _engine = TinyVocaEngine(Path(settings.TTS_MODEL_DIR), threads=settings.TTS_THREADS)
    return _engine
