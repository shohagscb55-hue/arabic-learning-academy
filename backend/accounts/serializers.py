from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .identity import normalize_phone
from .passwords import bengali_messages
from .models import InterfaceLanguage, LearningGoal, Role, UserProfile, VerificationCode

User = get_user_model()

PHONE_HELP_BN = "মোবাইল নম্বর দেশের কোডসহ লিখুন, যেমন +9665XXXXXXXX বা +8801XXXXXXXXX।"


def _password_errors(password, user):
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(bengali_messages(exc))
    return password


class UserProfileSerializer(serializers.ModelSerializer):
    goals = serializers.ListField(child=serializers.ChoiceField(choices=LearningGoal.choices), allow_empty=True)
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "photo_url", "interface_language", "address_form", "native_language", "nationality", "current_country",
            "arabic_level", "english_level", "goals", "show_english", "show_harakat", "daily_target_minutes",
            "speech_rate", "ai_difficulty", "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def get_photo_url(self, obj) -> str | None:
        # Served through an authenticated endpoint, never from a public media URL.
        return f"/api/v1/profiles/me/photo/?v={int(obj.updated_at.timestamp())}" if obj.photo else None


class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    roles = serializers.SerializerMethodField()
    email_verified = serializers.BooleanField(read_only=True)
    phone_verified = serializers.BooleanField(read_only=True)
    has_password = serializers.SerializerMethodField()
    is_guest = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "phone", "display_name", "email_verified", "phone_verified", "roles",
                  "is_staff", "has_password", "is_guest", "date_joined", "profile"]
        read_only_fields = ["id", "username", "is_staff", "date_joined"]

    def get_roles(self, obj) -> list[str]:
        return sorted(obj.roles)

    def get_has_password(self, obj) -> bool:
        return obj.has_usable_password()

    def get_is_guest(self, obj) -> bool:
        return obj.is_guest

    def validate_email(self, value):
        value = (value or "").strip().lower() or None
        if value and User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("এই ইমেইল দিয়ে আরেকটি অ্যাকাউন্ট আছে।")
        return value

    def validate_phone(self, value):
        if not value:
            return None
        phone = normalize_phone(value)
        if not phone:
            raise serializers.ValidationError(PHONE_HELP_BN)
        if User.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("এই মোবাইল নম্বর দিয়ে আরেকটি অ্যাকাউন্ট আছে।")
        return phone

    def validate(self, attrs):
        email = attrs.get("email", self.instance.email)
        phone = attrs.get("phone", self.instance.phone)
        if not email and not phone:
            raise serializers.ValidationError("ইমেইল অথবা মোবাইল নম্বর — অন্তত একটি থাকতে হবে।")
        return attrs

    def update(self, instance, validated_data):
        # Changing a contact detail means it must be verified again.
        if "email" in validated_data and validated_data["email"] != instance.email:
            instance.email_verified_at = None
        if "phone" in validated_data and validated_data["phone"] != instance.phone:
            instance.phone_verified_at = None
        return super().update(instance, validated_data)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=24)
    username = serializers.RegexField(r"^[A-Za-z0-9_.]{3,30}$", required=False, allow_blank=True,
                                      error_messages={"invalid": "ইউজারনেমে শুধু ইংরেজি অক্ষর, সংখ্যা, _ ও . (৩–৩০ অক্ষর)।"})
    display_name = serializers.CharField(required=False, allow_blank=True, max_length=120)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    interface_language = serializers.ChoiceField(choices=InterfaceLanguage.choices, required=False)

    def validate_email(self, value):
        value = (value or "").strip().lower()
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("এই ইমেইল দিয়ে আগেই অ্যাকাউন্ট খোলা হয়েছে।")
        return value or None

    def validate_phone(self, value):
        if not (value or "").strip():
            return None
        phone = normalize_phone(value)
        if not phone:
            raise serializers.ValidationError(PHONE_HELP_BN)
        if User.objects.filter(phone=phone).exists():
            raise serializers.ValidationError("এই মোবাইল নম্বর দিয়ে আগেই অ্যাকাউন্ট খোলা হয়েছে।")
        return phone

    def validate_username(self, value):
        value = (value or "").strip()
        if value and User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("এই ইউজারনেম আগেই নেওয়া হয়েছে।")
        return value or None

    def validate(self, attrs):
        if not attrs.get("email") and not attrs.get("phone"):
            raise serializers.ValidationError({"email": "ইমেইল অথবা মোবাইল নম্বর দিন।"})
        probe = User(username=attrs.get("username") or "", email=attrs.get("email"))
        try:
            validate_password(attrs["password"], probe)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": bengali_messages(exc)})
        return attrs


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField(required=False, allow_blank=True)
    username = serializers.CharField(required=False, allow_blank=True)  # backwards compatible field name
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        attrs["login"] = (attrs.get("login") or attrs.get("username") or "").strip()
        if not attrs["login"]:
            raise serializers.ValidationError({"login": "ইমেইল, মোবাইল বা ইউজারনেম লিখুন।"})
        return attrs


class CodeRequestSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=VerificationCode.Channel.choices)


class CodeConfirmSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=VerificationCode.Channel.choices)
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "৬ অঙ্কের কোড লিখুন।"})


class ForgotPasswordSerializer(serializers.Serializer):
    login = serializers.CharField()


class ResetPasswordSerializer(serializers.Serializer):
    login = serializers.CharField()
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "৬ অঙ্কের কোড লিখুন।"})
    new_password = serializers.CharField(write_only=True)


class OTPRequestSerializer(serializers.Serializer):
    phone = serializers.CharField()

    def validate_phone(self, value):
        phone = normalize_phone(value)
        if not phone:
            raise serializers.ValidationError(PHONE_HELP_BN)
        return phone


class OTPLoginSerializer(OTPRequestSerializer):
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "৬ অঙ্কের কোড লিখুন।"})


class GoogleLoginSerializer(serializers.Serializer):
    id_token = serializers.CharField()


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context["request"].user
        # Google-only accounts have no usable password yet and may set one without the old password.
        if user.has_usable_password() and not user.check_password(attrs.get("old_password") or ""):
            raise serializers.ValidationError({"old_password": "পুরোনো পাসওয়ার্ড সঠিক নয়।"})
        _password_errors(attrs["new_password"], user)
        return attrs


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    confirm = serializers.CharField(help_text='Type "DELETE" to confirm.')

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["confirm"].strip().upper() != "DELETE":
            raise serializers.ValidationError({"confirm": 'নিশ্চিত করতে "DELETE" লিখুন।'})
        if user.has_usable_password() and not user.check_password(attrs.get("password") or ""):
            raise serializers.ValidationError({"password": "পাসওয়ার্ড সঠিক নয়।"})
        return attrs


class RoleChangeSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Role.choices)


class AdminUserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "phone", "display_name", "roles", "is_active", "is_staff",
                  "email_verified_at", "phone_verified_at", "deletion_requested_at", "date_joined", "last_login"]
        read_only_fields = fields

    def get_roles(self, obj) -> list[str]:
        return sorted(r.role for r in obj.role_assignments.all())
