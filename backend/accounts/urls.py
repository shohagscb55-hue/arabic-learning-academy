from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("refresh/", views.RefreshView.as_view(), name="token-refresh"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("google/", views.GoogleLoginView.as_view(), name="google-login"),
    path("otp/request/", views.OTPRequestView.as_view(), name="otp-request"),
    path("otp/login/", views.OTPLoginView.as_view(), name="otp-login"),
    path("verify/request/", views.VerifyRequestView.as_view(), name="verify-request"),
    path("verify/confirm/", views.VerifyConfirmView.as_view(), name="verify-confirm"),
    path("password/forgot/", views.ForgotPasswordView.as_view(), name="password-forgot"),
    path("password/reset/", views.ResetPasswordView.as_view(), name="password-reset"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/export/", views.ExportDataView.as_view(), name="me-export"),
    path("me/delete/", views.DeleteAccountView.as_view(), name="me-delete"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("profile/photo/", views.ProfilePhotoView.as_view(), name="profile-photo"),
    path("change-password/", views.ChangePasswordView.as_view(), name="change-password"),
]
