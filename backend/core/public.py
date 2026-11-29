"""Shared pieces of the public (no login) read API."""
from django.conf import settings
from django.utils.cache import patch_cache_control
from rest_framework import permissions
from rest_framework.throttling import AnonRateThrottle

from core.translation import requested_language


class PublicRateThrottle(AnonRateThrottle):
    """Per IP. The website's server-side fetches are cached (ISR), so they stay far below this."""
    scope = "public"


class PublicAPIMixin:
    # No authentication at all: a stale token must not turn a public page into a 401.
    authentication_classes: list = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PublicRateThrottle]

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["lang"] = requested_language(self.request)
        return ctx

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        if response.status_code == 200:
            patch_cache_control(response, public=True, max_age=settings.PUBLIC_API_MAX_AGE)
            response["Vary"] = "Accept-Language"
        return response


def localized(obj, field: str, lang: str) -> str:
    """`title_en` / `title_ar` columns when present, else the Bengali column."""
    return getattr(obj, f"{field}_{lang}", "") or getattr(obj, f"{field}_bn")
