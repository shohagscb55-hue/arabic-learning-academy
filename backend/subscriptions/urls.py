from django.urls import path

from . import views

urlpatterns = [
    path("subscriptions/plans/", views.PlansView.as_view(), name="plans"),
    path("subscriptions/me/", views.MySubscriptionView.as_view(), name="my-subscription"),
    path("subscriptions/google-play/verify/", views.GooglePlayVerifyView.as_view(), name="play-verify"),
    path("subscriptions/google-play/rtdn/", views.GooglePlayRTDNView.as_view(), name="play-rtdn"),
]
