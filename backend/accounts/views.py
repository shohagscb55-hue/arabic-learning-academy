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
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from core.audit import audit
from core.exceptions import error_response
from core.throttles import AuthRateThrottle, ExportRateThrottle, GuestRateThrottle, OTPRateThrottle

from . import google
from .export import export_user_data
from .identity import find_user, unique_username
from .messaging import DeliveryUnavailable
from .passwords import bengali_messages
from .models import UserProfile, VerificationCode
from .serializers import (
    ChangePasswordSerializer, CodeConfirmSerializer, CodeRequestSerializer, DeleteAccountSerializer,
    ForgotPasswordSerializer, GoogleLoginSerializer, LoginSerializer, OTPLoginSerializer, OTPRequestSerializer,
    RegisterSerializer, ResetPasswordSerializer, UserProfileSerializer, UserSerializer,
)
from .services import CodeRateLimited, latest_code, logout_everywhere, send_code, tokens_for
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view, inline_serializer
from rest_framework import serializers as drf_serializers

from core.schema import MessageSerializer, errors

SESSION = inline_serializer("Session", {"access": drf_serializers.CharField(), "refresh": drf_serializers.CharField(),
                                        "user": UserSerializer()})
VERIFY_RESULT = inline_serializer("VerifyResult", {"message_bn": drf_serializers.CharField(), "user": UserSerializer()})

User = get_user_model()
Purpose, Channel = VerificationCode.Purpose, VerificationCode.Channel

BAD_LOGIN_BN = "লগইনের তথ্য সঠিক নয়।"
CODE_SENT_BN = "কোড পাঠানো হয়েছে। ১০ মিনিটের মধ্যে ব্যবহার করুন।"
BAD_CODE_BN = "কোডটি সঠিক নয় বা মেয়াদ শেষ হয়ে গেছে।"
RATE_BN = "একটু পরে আবার কোড চাইতে পারবেন (প্রতি মিনিটে একবার, ঘণ্টায় সর্বোচ্চ ৫ বার)।"
SMS_OFF_BN = "মোবাইলে কোড পাঠানোর সেবা এখনো চালু হয়নি। ইমেইল ব্যবহার করুন।"
EMAIL_OFF_BN = "এই মুহূর্তে ইমেইলে কোড পাঠানো যাচ্ছে না। পরে আবার চেষ্টা করুন।"
DUMMY_HASH = make_password("timing-equaliser")


def session_payload(user) -> dict:
    return {**tokens_for(user), "user": UserSerializer(user).data}


def _send(user, channel, purpose, target):
    try:
        send_code(user, channel=channel, purpose=purpose, target=target)
    except CodeRateLimited:
        return error_response("rate_limited", status.HTTP_429_TOO_MANY_REQUESTS, message_bn=RATE_BN)
    except DeliveryUnavailable as exc:
        if exc.channel == Channel.EMAIL:
            return error_response("email_unavailable", status.HTTP_503_SERVICE_UNAVAILABLE, message_bn=EMAIL_OFF_BN)
        return error_response("sms_unavailable", status.HTTP_503_SERVICE_UNAVAILABLE, message_bn=SMS_OFF_BN)
    return None


# ---------------------------------------------------------------- registration / login
@extend_schema(tags=["auth"], request=RegisterSerializer, responses={201: SESSION, **errors(400, 429)})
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
        # Verification is not required to start learning; the code is sent right away. A delivery failure
        # (e-mail / SMS not configured or down) must not fail the registration: the account exists and the
        # learner can ask for a new code later.
        if user.email:
            _send(user, Channel.EMAIL, Purpose.VERIFY_EMAIL, user.email)
        elif user.phone:
            _send(user, Channel.SMS, Purpose.VERIFY_PHONE, user.phone)
        user.refresh_from_db()
        return Response(session_payload(user), status=status.HTTP_201_CREATED)


@extend_schema(tags=["auth"], request=None, responses={201: SESSION, **errors(404, 429)})
class GuestView(APIView):
    """Creates an anonymous guest account and signs it in (only while GUEST_ACCESS_ENABLED is on).

    Guests learn exactly like registered learners; their progress lives in this account for as long as the
    browser keeps the session. Limited per IP (THROTTLE_GUEST) because every guest gets its own AI quota.
    """

    permission_classes = [permissions.AllowAny]
    throttle_classes = [GuestRateThrottle]

    def post(self, request):
        from django.conf import settings
        import secrets
        if not settings.GUEST_ACCESS_ENABLED:
            return error_response("not_found", status.HTTP_404_NOT_FOUND, message_bn="অতিথি প্রবেশ চালু নেই।")
        user = User(username=f"{User.GUEST_PREFIX}{secrets.token_hex(6)}", display_name="অতিথি")
        user.set_unusable_password()
        user.save()
        audit(request, "auth.guest", actor=user, target=user)
        return Response(session_payload(user), status=status.HTTP_201_CREATED)


@extend_schema(tags=["auth"], request=LoginSerializer, responses={200: SESSION, **errors(400, 401, 429)})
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
            return error_response("invalid_credentials", status.HTTP_401_UNAUTHORIZED, message_bn=BAD_LOGIN_BN)
        update_last_login(None, user)
        audit(request, "auth.login", actor=user, method="password")
        return Response(session_payload(user))


class RefreshView(TokenRefreshView):
    throttle_classes = [AuthRateThrottle]


@extend_schema(tags=["auth"], request=inline_serializer("LogoutRequest", {"refresh": drf_serializers.CharField()}), responses={205: None})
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
@extend_schema(tags=["auth"], request=CodeRequestSerializer, responses={200: MessageSerializer, **errors(400, 429, 503)})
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


@extend_schema(tags=["auth"], request=CodeConfirmSerializer, responses={200: VERIFY_RESULT, **errors(400)})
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
            return error_response("invalid_code", status.HTTP_400_BAD_REQUEST, message_bn=BAD_CODE_BN)
        field = "email_verified_at" if email else "phone_verified_at"
        setattr(user, field, timezone.now())
        user.save(update_fields=[field])
        audit(request, f"auth.verify_{'email' if email else 'phone'}", target=user)
        return Response({"message_bn": "যাচাই সম্পন্ন হয়েছে। ✅", "user": UserSerializer(user).data})


# ---------------------------------------------------------------- password reset
@extend_schema(tags=["auth"], request=ForgotPasswordSerializer, responses={200: MessageSerializer})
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


@extend_schema(tags=["auth"], request=ResetPasswordSerializer, responses={200: MessageSerializer, **errors(400)})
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
            return error_response("invalid_code", status.HTTP_400_BAD_REQUEST, message_bn=BAD_CODE_BN)
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError
        try:
            validate_password(ser.validated_data["new_password"], user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": bengali_messages(exc)})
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
@extend_schema(tags=["auth"], request=OTPRequestSerializer, responses={200: MessageSerializer, **errors(400, 503)})
class OTPRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [OTPRateThrottle]
    GENERIC = {"message_bn": "এই নম্বরে কোনো অ্যাকাউন্ট থাকলে লগইন কোড পাঠানো হয়েছে।"}

    def post(self, request):
        ser = OTPRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        from .messaging import sms_available
        if not sms_available():
            return error_response("sms_unavailable", status.HTTP_503_SERVICE_UNAVAILABLE, message_bn=SMS_OFF_BN)
        user = User.objects.filter(phone=ser.validated_data["phone"], is_active=True).first()
        if user:
            try:
                send_code(user, channel=Channel.SMS, purpose=Purpose.LOGIN, target=user.phone)
            except (CodeRateLimited, DeliveryUnavailable):
                pass
        return Response(self.GENERIC)


@extend_schema(tags=["auth"], request=OTPLoginSerializer, responses={200: SESSION, **errors(400)})
class OTPLoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [OTPRateThrottle]

    def post(self, request):
        ser = OTPLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = User.objects.filter(phone=ser.validated_data["phone"], is_active=True).first()
        code = latest_code(user, purpose=Purpose.LOGIN, target=user.phone) if user else None
        if not code or not code.check_code(ser.validated_data["code"]):
            return error_response("invalid_code", status.HTTP_400_BAD_REQUEST, message_bn=BAD_CODE_BN)
        if not user.phone_verified:
            user.phone_verified_at = timezone.now()
            user.save(update_fields=["phone_verified_at"])
        update_last_login(None, user)
        audit(request, "auth.login", actor=user, method="otp")
        return Response(session_payload(user))


# ---------------------------------------------------------------- Google
@extend_schema(tags=["auth"], request=GoogleLoginSerializer, responses={200: SESSION, 201: SESSION, **errors(401, 503)})
class GoogleLoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        ser = GoogleLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            claims = google.verify_id_token(ser.validated_data["id_token"])
        except google.GoogleNotConfigured:
            return error_response("google_disabled", status.HTTP_503_SERVICE_UNAVAILABLE, message_bn="Google দিয়ে লগইন এখনো চালু হয়নি।")
        except google.GoogleAuthError:
            return error_response("invalid_google_token", status.HTTP_401_UNAUTHORIZED, message_bn="Google লগইন যাচাই করা যায়নি।")
        email = claims["email"].lower()
        user = User.objects.filter(email__iexact=email).first()
        created = False
        if user is None:
            user = User.objects.create_user(username=unique_username(email), email=email,
                                            display_name=claims.get("name", "")[:120])
            user.set_unusable_password()
            created = True
        if not user.is_active:
            return error_response("inactive", status.HTTP_401_UNAUTHORIZED, message_bn=BAD_LOGIN_BN)
        if not user.email_verified:
            user.email_verified_at = timezone.now()  # Google has verified this address
        user.save()
        update_last_login(None, user)
        audit(request, "auth.register" if created else "auth.login", actor=user, method="google")
        return Response(session_payload(user), status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


# ---------------------------------------------------------------- account & profile
@extend_schema(tags=["users"])
class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


@extend_schema(tags=["profiles"])
class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer

    def get_object(self):
        return self.request.user.profile


@extend_schema_view(
    get=extend_schema(tags=["profiles"], responses={(200, "image/jpeg"): OpenApiTypes.BINARY, **errors(404)}),
    post=extend_schema(tags=["profiles"], request={"multipart/form-data": inline_serializer(
        "PhotoUpload", {"photo": drf_serializers.ImageField()})}, responses={201: UserProfileSerializer, **errors(400)}),
    delete=extend_schema(tags=["profiles"], responses={204: None}),
)
class ProfilePhotoView(APIView):
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    MAX_BYTES = 5 * 1024 * 1024

    def get(self, request):
        profile = request.user.profile
        if not profile.photo:
            raise NotFound()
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


@extend_schema(tags=["auth"], request=ChangePasswordSerializer, responses={200: MessageSerializer, **errors(400)})
class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        audit(request, "auth.password_change", target=request.user)
        return Response({"message_bn": "পাসওয়ার্ড পরিবর্তন হয়েছে।"})


@extend_schema(tags=["users"], responses={(200, "application/json"): OpenApiResponse(OpenApiTypes.OBJECT, description="All personal data as a JSON download")})
class ExportDataView(APIView):
    throttle_classes = [ExportRateThrottle]

    def get(self, request):
        data = export_user_data(request.user)
        audit(request, "account.export", target=request.user)
        resp = HttpResponse(json.dumps(data, ensure_ascii=False, indent=2, default=str),
                            content_type="application/json; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="arabic-academy-data-{request.user.pk}.json"'
        return resp


@extend_schema(tags=["users"], request=DeleteAccountSerializer, responses={200: MessageSerializer, **errors(400)})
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
