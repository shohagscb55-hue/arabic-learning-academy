from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def health(request):
    return JsonResponse({"status": "ok"})


# Every app's urls.py holds paths relative to /api/v1/ (e.g. "lessons/", "auth/login/").
API_V1_APPS = ["accounts", "courses", "textbooks", "vocabulary", "saudi_arabic", "culture", "examinations",
               "progress", "youtube", "ai_teacher", "audio", "notifications", "core", "subscriptions", "arabic_tts", "typing_practice"]

from core.ops import ready  # noqa: E402

api_v1 = [path("health/", health, name="health"), path("health/ready/", ready, name="health-ready")]
api_v1 += [path("", include(f"{app}.urls")) for app in API_V1_APPS]
api_v1 += [
    path("admin/", include("accounts.admin_urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),          # unversioned, for uptime monitors
    path("api/v1/", include(api_v1)),
]

if settings.DEBUG:
    # Only audio is public media; private book pages are served through an authenticated endpoint.
    urlpatterns += static(settings.MEDIA_URL + "audio/", document_root=settings.MEDIA_ROOT / "audio")
elif settings.SERVE_AUDIO_MEDIA:
    from django.urls import re_path
    from django.views.static import serve

    urlpatterns += [re_path(r"^media/audio/(?P<path>.+)$", serve, {"document_root": settings.MEDIA_ROOT / "audio"})]
