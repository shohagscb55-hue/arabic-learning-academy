from django.urls import path

from . import views

# Mounted at /api/v1/
urlpatterns = [
    # auth
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/guest/", views.GuestView.as_view(), name="guest"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/refresh/", views.RefreshView.as_view(), name="token-refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/google/", views.GoogleLoginView.as_view(), name="google-login"),
    path("auth/otp/request/", views.OTPRequestView.as_view(), name="otp-request"),
    path("auth/otp/login/", views.OTPLoginView.as_view(), name="otp-login"),
    path("auth/verify/request/", views.VerifyRequestView.as_view(), name="verify-request"),
    path("auth/verify/confirm/", views.VerifyConfirmView.as_view(), name="verify-confirm"),
    path("auth/password/forgot/", views.ForgotPasswordView.as_view(), name="password-forgot"),
    path("auth/password/reset/", views.ResetPasswordView.as_view(), name="password-reset"),
    path("auth/password/change/", views.ChangePasswordView.as_view(), name="password-change"),
    # users
    path("users/me/", views.MeView.as_view(), name="me"),
    path("users/me/export/", views.ExportDataView.as_view(), name="me-export"),
    path("users/me/delete/", views.DeleteAccountView.as_view(), name="me-delete"),
    # profiles
    path("profiles/me/", views.ProfileView.as_view(), name="profile"),
    path("profiles/me/photo/", views.ProfilePhotoView.as_view(), name="profile-photo"),
]
