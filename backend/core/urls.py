from django.urls import path

from . import cms

urlpatterns = [
    path("cms/dashboard/", cms.DashboardView.as_view(), name="cms-dashboard"),
    path("cms/content/", cms.ContentListView.as_view(), name="cms-content"),
    path("cms/content/<str:kind>/<int:pk>/transition/", cms.TransitionView.as_view(), name="cms-transition"),
    path("cms/content/<str:kind>/<int:pk>/history/", cms.HistoryView.as_view(), name="cms-history"),
    path("cms/content/<str:kind>/<int:pk>/preview/", cms.PreviewView.as_view(), name="cms-preview"),
]
