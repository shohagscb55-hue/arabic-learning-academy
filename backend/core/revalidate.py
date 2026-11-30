"""Tell the Next.js website to refresh its cached public pages when content changes.

Public pages are rendered once and cached (ISR, also re-checked every few minutes). After an editor saves
content, Django POSTs to WEB_REVALIDATE_URL so the next visitor gets the new version. Fire-and-forget:
the website keeps serving the old page if this call fails, and the time-based refresh still applies.
"""
import json
import logging
import threading
import urllib.request

from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save

logger = logging.getLogger(__name__)

PUBLIC_MODELS = [
    "courses.Course", "courses.CourseTranslation", "courses.Unit", "courses.Chapter", "courses.Lesson",
    "courses.LessonTranslation", "vocabulary.Vocabulary", "vocabulary.VocabularyTranslation",
    "saudi_arabic.ArabicExpression", "saudi_arabic.ExpressionTranslation", "saudi_arabic.Dialogue",
    "saudi_arabic.DialogueLine", "culture.CulturalTopic", "culture.CulturalTopicTranslation",
]


_lock = threading.Lock()
_timer: threading.Timer | None = None
DEBOUNCE_SECONDS = 1.0


def _post():
    if not settings.WEB_REVALIDATE_URL.startswith(("http://", "https://")):
        logger.warning("WEB_REVALIDATE_URL must be an http(s) URL; not calling it")
        return
    req = urllib.request.Request(
        settings.WEB_REVALIDATE_URL, data=json.dumps({"tag": "content"}).encode(), method="POST",
        headers={"Content-Type": "application/json", "X-Revalidate-Secret": settings.WEB_REVALIDATE_SECRET})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp.read()
    except Exception as exc:  # noqa: BLE001 - never break a save because the website is down
        logger.warning("Website revalidation failed: %s", exc)


def _schedule():
    """Coalesce bursts (an import saving hundreds of rows) into one call."""
    global _timer
    with _lock:
        if _timer is not None and _timer.is_alive():
            return
        _timer = threading.Timer(DEBOUNCE_SECONDS, _post)
        _timer.daemon = True
        _timer.start()


def request_revalidation(**kwargs):
    if settings.WEB_REVALIDATE_URL and settings.WEB_REVALIDATE_SECRET:
        transaction.on_commit(_schedule)  # only after the change is really saved


def connect():
    for label in PUBLIC_MODELS:
        model = apps.get_model(label)
        post_save.connect(request_revalidation, sender=model, dispatch_uid=f"revalidate-save-{label}")
        post_delete.connect(request_revalidation, sender=model, dispatch_uid=f"revalidate-delete-{label}")
    m2m_changed.connect(request_revalidation, sender=apps.get_model("culture.CulturalTopic").key_phrases.through,
                        dispatch_uid="revalidate-culture-phrases")
