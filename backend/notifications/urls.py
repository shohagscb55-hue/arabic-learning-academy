from django.urls import path

from . import views

urlpatterns = [
    path("notifications/devices/", views.DeviceView.as_view(), name="push-device"),
    path("app/version/", views.AppVersionView.as_view(), name="app-version"),
]
