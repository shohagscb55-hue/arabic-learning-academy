from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/auth/", include("accounts.urls")),
    path("api/curriculum/", include("curriculum.urls")),
    path("api/assessment/", include("assessment.urls")),
    path("api/progress/", include("progress.urls")),
    path("api/videos/", include("videos.urls")),
    path("api/ai/", include("ai_teacher.urls")),
]

if settings.DEBUG:
    # Only audio is public media; private book pages are served through an authenticated endpoint.
    urlpatterns += static(settings.MEDIA_URL + "audio/", document_root=settings.MEDIA_ROOT / "audio")
