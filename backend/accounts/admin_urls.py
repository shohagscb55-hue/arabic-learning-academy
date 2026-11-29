from rest_framework.routers import SimpleRouter

from .admin_views import AdminUserViewSet

# Mounted at /api/v1/admin/
router = SimpleRouter()
router.register("users", AdminUserViewSet, basename="admin-user")

urlpatterns = router.urls
