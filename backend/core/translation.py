"""Content translations.

Transition rule (until the API v1 milestone drops the legacy columns): the parent's `*_bn` / `*_en`
columns stay canonical for Bengali and English and are mirrored into the translation table on save.
Other languages (Arabic, future ones) are written directly as translation rows.
"""
from django.db import models

DEFAULT_LANGUAGE = "bn"
CONTENT_LANGUAGES = [("bn", "Bengali"), ("en", "English"), ("ar", "Arabic")]


def mirror_legacy(parent, translation_model, fk_name: str, mapping: dict[str, dict[str, str]]) -> None:
    """mapping = {"bn": {"title": "title_bn", ...}, "en": {...}}. Creates/updates rows; skips empty ones."""
    for lang, fields in mapping.items():
        values = {target: getattr(parent, source) or "" for target, source in fields.items()}
        if not any(values.values()):
            continue
        translation_model.objects.update_or_create(**{fk_name: parent, "language": lang}, defaults=values)


def requested_language(request) -> str:
    """?lang= wins, then Accept-Language (bn/en/ar), else Bengali."""
    supported = {"bn", "en", "ar"}
    if request is not None:
        q = (request.query_params.get("lang") if hasattr(request, "query_params") else None) or ""
        if q in supported:
            return q
        header = request.META.get("HTTP_ACCEPT_LANGUAGE", "")
        for part in header.split(","):
            code = part.split(";")[0].strip().lower()[:2]
            if code in supported:
                return code
    return DEFAULT_LANGUAGE


def pick(translations, lang: str):
    """Best translation row for `lang`, falling back to Bengali, then anything."""
    rows = {t.language: t for t in translations}
    return rows.get(lang) or rows.get(DEFAULT_LANGUAGE) or next(iter(rows.values()), None)


class TranslationBase(models.Model):
    language = models.CharField(max_length=8, db_index=True)

    class Meta:
        abstract = True
