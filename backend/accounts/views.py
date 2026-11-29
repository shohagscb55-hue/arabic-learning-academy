import io
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import update_last_login
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from rest_framework import generics, parsers, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from core.audit import audit
from core.throttles import AuthRateThrottle, ExportRateThrottle, OTPRateThrottle

from . import google
from .export import export_user_data
from .identity import find_user, unique_username
from .messaging import DeliveryUnavailable
from .models import UserProfile, VerificationCode
from .serializers import (
    ChangePasswordSerializer, CodeConfirmSerializer, CodeRequestSerializer, DeleteAccountSerializer,
    ForgotPasswordSerializer, GoogleLoginSerializer, LoginSerializer, OTPLoginSerializer, OTPRequestSerializer,
    RegisterSerializer, ResetPasswordSerializer, UserProfileSerializer, UserSerializer,
)
from .services import CodeRateLimited, latest_code, logout_everywhere, send_code, tokens_for

User = get_user_model()
Purpose, Channel = VerificationCode.Purpose, VerificationCode.Channel

BAD_LOGIN_BN = "লগইনের তথ্য সঠিক নয়।"
CODE_SENT_BN = "কোড পাঠানো হয়েছে। ১০ মিনিটের মধ্যে ব্যবহার করুন।"
BAD_CODE_BN = "কোডটি সঠিক নয় বা মেয়াদ শেষ হয়ে গেছে।"
RATE_BN = "একটু পরে আবার কোড চাইতে পারবেন (প্রতি মিনিটে একবার, ঘণ্টায় সর্বোচ্চ ৫ বার)।"
SMS_OFF_BN = "মোবাইলে কোড পাঠানোর সেবা এখনো চালু হয়নি। ইমেইল ব্যবহার করুন।"
DUMMY_HASH = make_password("timing-equaliser")


def session_payload(user) -> dict:
    return {**tokens_for(user), "user": UserSerializer(user).data}


def _send(user, channel, purpose, target):
    try:
        send_code(user, channel=channel, purpose=purpose, target=target)
    except CodeRateLimited:
        return Response({"detail": "rate_limited", "message_bn": RATE_BN}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    except DeliveryUnavailable:
        return Response({"detail": "sms_unavailable", "message_bn": SMS_OFF_BN}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return None


# ---------------------------------------------------------------- registration / login
class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        with transaction.atomic():
            user = User.objects.create_user(
                username=d.get("username") or unique_username(d.get("email") or d.get("phone") or "learner"),
                email=d.get("email"), phone=d.get("phone"), password=d["password"],
                display_name=d.get("display_name", ""),
            )
            if d.get("interface_language"):
                UserProfile.objects.filter(user=user).update(interface_language=d["interface_language"])
        audit(request, "auth.register", actor=user, target=user, channel="email" if user.email else "phone")
        # Verification is not required to start learning; the code is sent right away.
        if user.email:
            _send(user, Channel.EMAIL, Purpose.VERIFY_EMAIL, user.email)
        elif user.phone:
            _send(user, Channel.SMS, Purpose.VERIFY_PHONE, user.phone)
        user.refresh_from_db()
        return Response(session_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """Accepts an email, phone number (+country code) or username together with the password."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = find_user(ser.validated_data["login"])
        password = ser.validated_data["password"]
        if user is None:
            check_password(password, DUMMY_HASH)  # same hashing cost whether or not the account exists
        if user is None or not user.check_password(password) or not user.is_active:
            audit(request, "auth.login_failed", login=ser.validated_data["login"][:60])
            return Response({"detail": "invalid_credentials", "message_bn": BAD_LOGIN_BN},
                            status=status.HTTP_401_UNAUTHORIZED)
        update_last_login(None, user)
        audit(request, "auth.login", actor=user, method="password")
        return Response(session_payload(user))


class RefreshView(TokenRefreshView):
    throttle_classes = [AuthRateThrottle]


class LogoutView(APIView):
    """Blacklists the refresh token so it can no longer mint access tokens."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            RefreshToken(request.data.get("refresh", "")).blacklist()
        except TokenError:
            pass
        return Response(status=status.HTTP_205_RESET_CONTENT)


# ---------------------------------------------------------------- verification of email / phone
class VerifyRequestView(APIView):
    throttle_classes = [OTPRateThrottle]

    def post(self, request):
        ser = CodeRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user, channel = request.user, ser.validated_data["channel"]
        target = user.email if channel == Channel.EMAIL else user.phone
        if not target:
            raise ValidationError({"channel": "এই অ্যাকাউন্টে এই তথ্য নেই। আগে প্রোফাইলে যোগ করুন।"})
        if (channel == Channel.EMAIL and user.email_verified) or (channel == Channel.SMS and user.phone_verified):
            return Response({"message_bn": "এটি আগেই যাচাই করা আছে।"})
        purpose = Purpose.VERIFY_EMAIL if channel == Channel.EMAIL else Purpose.VERIFY_PHONE
        return _send(user, channel, purpose, target) or Response({"message_bn": CODE_SENT_BN})


class VerifyConfirmView(APIView):
    throttle_classes = [OTPRateThrottle]

    def post(self, request):
        ser = CodeConfirmSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user, channel = request.user, ser.validated_data["channel"]
        email = channel == Channel.EMAIL
        target = user.email if email else user.phone
        code = latest_code(user, purpose=Purpose.VERIFY_EMAIL if email else Purpose.VERIFY_PHONE, target=target or "")
        if not code or not code.check_code(ser.validated_data["code"]):
            return Response({"detail": "invalid_code", "message_bn": BAD_CODE_BN}, status=status.HTTP_400_BAD_REQUEST)
        field = "email_verified_at" if email else "phone_verified_at"
        setattr(user, field, timezone.now())
        user.save(update_fields=[field])
        audit(request, f"auth.verify_{'email' if email else 'phone'}", target=user)
        return Response({"message_bn": "যাচাই সম্পন্ন হয়েছে। ✅", "user": UserSerializer(user).data})


# ---------------------------------------------------------------- password reset
class ForgotPasswordView(APIView):
    """Always answers the same way so it cannot be used to discover which accounts exist."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [OTPRateThrottle]
    GENERIC = {"message_bn": "এই তথ্যে কোনো অ্যাকাউন্ট থাকলে একটি রিসেট কোড পাঠানো হয়েছে।"}

    def post(self, request):
        ser = ForgotPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = find_user(ser.validated_data["login"])
        if user and user.is_active:
            channel, target = (Channel.EMAIL, user.email) if user.email else (Channel.SMS, user.phone)
            try:
                send_code(user, channel=channel, purpose=Purpose.RESET_PASSWORD, target=target)
                audit(request, "auth.password_reset_requested", actor=user, channel=channel)
            except (CodeRateLimited, DeliveryUnavailable):
                pass  # same response either way
        return Response(self.GENERIC)


class ResetPasswordView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [OTPRateThrottle]

    def post(self, request):
        ser = ResetPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = find_user(ser.validated_data["login"])
        target = (user.email or user.phone) if user else ""
        code = latest_code(user, purpose=Purpose.RESET_PASSWORD, target=target) if user else None
        if not code or not code.check_code(ser.validated_data["code"]):
            return Response({"detail": "invalid_code", "message_bn": BAD_CODE_BN}, status=status.HTTP_400_BAD_REQUEST)
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError
        try:
            validate_password(ser.validated_data["new_password"], user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": list(exc.messages)})
        user.set_password(ser.validated_data["new_password"])
        # Receiving the code proves control of that email / phone.
        if code.channel == Channel.EMAIL and not user.email_verified:
            user.email_verified_at = timezone.now()
        if code.channel == Channel.SMS and not user.phone_verified:
            user.phone_verified_at = timezone.now()
        user.save()
        logout_everywhere(user)
        audit(request, "auth.password_reset", actor=user, target=user)
        return Response({"message_bn": "পাসওয়ার্ড পরিবর্তন হয়েছে। এখন নতুন পাসওয়ার্ড দিয়ে লগইন করুন।"})


# ---------------------------------------------------------------- one-time code login (phone)
class OTPRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [OTPRateThrottle]
    GENERIC = {"message_bn": "এই নম্বরে কোনো অ্যাকাউন্ট থাকলে লগইন কোড পাঠানো হয়েছে।"}

    def post(self, request):
        ser = OTPRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        from .messaging import sms_available
        if not sms_available():
            return Response({"detail": "sms_unavailable", "message_bn": SMS_OFF_BN},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        user = User.objects.filter(phone=ser.validated_data["phone"], is_active=True).first()
        if user:
            try:
                send_code(user, channel=Channel.SMS, purpose=Purpose.LOGIN, target=user.phone)
            except (CodeRateLimited, DeliveryUnavailable):
                pass
        return Response(self.GENERIC)


class OTPLoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [OTPRateThrottle]

    def post(self, request):
        ser = OTPLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = User.objects.filter(phone=ser.validated_data["phone"], is_active=True).first()
        code = latest_code(user, purpose=Purpose.LOGIN, target=user.phone) if user else None
        if not code or not code.check_code(ser.validated_data["code"]):
            return Response({"detail": "invalid_code", "message_bn": BAD_CODE_BN}, status=status.HTTP_400_BAD_REQUEST)
        if not user.phone_verified:
            user.phone_verified_at = timezone.now()
            user.save(update_fields=["phone_verified_at"])
        update_last_login(None, user)
        audit(request, "auth.login", actor=user, method="otp")
        return Response(session_payload(user))


# ---------------------------------------------------------------- Google
class GoogleLoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        ser = GoogleLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            claims = google.verify_id_token(ser.validated_data["id_token"])
        except google.GoogleNotConfigured:
            return Response({"detail": "google_disabled", "message_bn": "Google দিয়ে লগইন এখনো চালু হয়নি।"},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except google.GoogleAuthError:
            return Response({"detail": "invalid_google_token", "message_bn": "Google লগইন যাচাই করা যায়নি।"},
                            status=status.HTTP_401_UNAUTHORIZED)
        email = claims["email"].lower()
        user = User.objects.filter(email__iexact=email).first()
        created = False
        if user is None:
            user = User.objects.create_user(username=unique_username(email), email=email,
                                            display_name=claims.get("name", "")[:120])
            user.set_unusable_password()
            created = True
        if not user.is_active:
            return Response({"detail": "inactive", "message_bn": BAD_LOGIN_BN}, status=status.HTTP_401_UNAUTHORIZED)
        if not user.email_verified:
            user.email_verified_at = timezone.now()  # Google has verified this address
        user.save()
        update_last_login(None, user)
        audit(request, "auth.register" if created else "auth.login", actor=user, method="google")
        return Response(session_payload(user), status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


# ---------------------------------------------------------------- account & profile
class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer

    def get_object(self):
        return self.request.user.profile


class ProfilePhotoView(APIView):
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    MAX_BYTES = 5 * 1024 * 1024

    def get(self, request):
        profile = request.user.profile
        if not profile.photo:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return FileResponse(profile.photo.open("rb"), content_type="image/jpeg")

    def post(self, request):
        from PIL import Image, ImageOps, UnidentifiedImageError

        upload = request.FILES.get("photo")
        if upload is None:
            raise ValidationError({"photo": "একটি ছবি বেছে নিন।"})
        if upload.size > self.MAX_BYTES:
            raise ValidationError({"photo": "ছবি ৫ MB এর বেশি হতে পারবে না।"})
        try:
            Image.open(upload).verify()  # rejects non-images and truncated files
            upload.seek(0)
            img = ImageOps.exif_transpose(Image.open(upload)).convert("RGB")
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise ValidationError({"photo": "এটি সঠিক ছবি নয় (JPG, PNG বা WebP দিন)।"})
        img.thumbnail((512, 512))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)  # re-encoding strips metadata and payloads
        profile = request.user.profile
        old = profile.photo.name if profile.photo else None
        profile.photo.save("photo.jpg", ContentFile(out.getvalue()), save=True)
        if old:
            profile.photo.storage.delete(old)
        return Response(UserProfileSerializer(profile).data, status=status.HTTP_201_CREATED)

    def delete(self, request):
        profile = request.user.profile
        if profile.photo:
            profile.photo.delete(save=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        audit(request, "auth.password_change", target=request.user)
        return Response({"message_bn": "পাসওয়ার্ড পরিবর্তন হয়েছে।"})


class ExportDataView(APIView):
    throttle_classes = [ExportRateThrottle]

    def get(self, request):
        data = export_user_data(request.user)
        audit(request, "account.export", target=request.user)
        resp = HttpResponse(json.dumps(data, ensure_ascii=False, indent=2, default=str),
                            content_type="application/json; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="arabic-academy-data-{request.user.pk}.json"'
        return resp


class DeleteAccountView(APIView):
    """Deactivates the account now; personal data is erased after the grace period
    (manage.py purge_deleted_accounts)."""

    def post(self, request):
        ser = DeleteAccountSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        user = request.user
        user.is_active = False
        user.deletion_requested_at = timezone.now()
        user.save(update_fields=["is_active", "deletion_requested_at"])
        logout_everywhere(user)
        audit(request, "account.deletion_requested", actor=user, target=user)
        from django.conf import settings
        return Response({"message_bn": f"আপনার অ্যাকাউন্ট বন্ধ করা হয়েছে। {settings.ACCOUNT_DELETION_GRACE_DAYS} দিন পর "
                                       "সব তথ্য স্থায়ীভাবে মুছে ফেলা হবে। এর আগে মত বদলালে সাপোর্টে যোগাযোগ করুন।"})
