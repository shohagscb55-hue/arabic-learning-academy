"""Arabic and Bengali text normalisation used for grading and pronunciation checks."""
import re
import unicodedata

# Harakat (fatha, damma, kasra, tanwin, shadda, sukun, superscript alef, etc.) and Quranic marks.
_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"
_PUNCT = re.compile(r"[،؛؟٪-٭۔.,!?;:\"'()\[\]{}«»…\-–—।]")
_SPACES = re.compile(r"\s+")

_ARABIC_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي",
    "ؤ": "و",
    "ة": "ه",
})

_ARABIC_LETTER = re.compile(r"[؀-ۿ]")


def strip_diacritics(text: str) -> str:
    return _DIACRITICS.sub("", text or "")


def normalize_arabic(text: str) -> str:
    """Lenient form for comparing answers: no harakat, unified hamza seats, no punctuation."""
    text = unicodedata.normalize("NFC", text or "")
    text = strip_diacritics(text).replace(_TATWEEL, "")
    text = text.translate(_ARABIC_MAP)
    text = _PUNCT.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def normalize_text(text: str) -> str:
    """Generic normaliser for Bengali / English answers."""
    text = unicodedata.normalize("NFC", text or "").casefold()
    text = _PUNCT.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def contains_arabic(text: str) -> bool:
    return bool(_ARABIC_LETTER.search(text or ""))


def normalize_any(text: str) -> str:
    return normalize_arabic(text) if contains_arabic(text) else normalize_text(text)


def similarity(a: str, b: str) -> float:
    """Character-level similarity in [0, 1] (Levenshtein ratio) on normalised Arabic."""
    a, b = normalize_arabic(a).replace(" ", ""), normalize_arabic(b).replace(" ", "")
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return 1 - prev[-1] / max(len(a), len(b))
