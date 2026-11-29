from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok"})


# URL paths are unchanged from the pre-restructure API so the website keeps working.
# The versioned /api/v1/ layout replaces these in the API milestone.
urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/auth/", include("accounts.urls")),
    path("api/admin/", include("accounts.admin_urls")),
    path("api/", include("courses.urls")),
    path("api/", include("textbooks.urls")),
    path("api/", include("vocabulary.urls")),
    path("api/", include("saudi_arabic.urls")),
    path("api/", include("culture.urls")),
    path("api/assessment/", include("examinations.urls")),
    path("api/progress/", include("progress.urls")),
    path("api/videos/", include("youtube.urls")),
    path("api/ai/", include("ai_teacher.urls")),
]

if settings.DEBUG:
    # Only audio is public media; private book pages are served through an authenticated endpoint.
    urlpatterns += static(settings.MEDIA_URL + "audio/", document_root=settings.MEDIA_ROOT / "audio")
