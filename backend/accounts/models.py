import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

E164 = RegexValidator(r"^\+[1-9]\d{7,14}$", "Phone must be in international format, e.g. +9665XXXXXXXX.")


class Role(models.TextChoices):
    SUPER_ADMIN = "super_admin", "Super Admin"
    ADMIN = "admin", "Admin"
    CONTENT_MANAGER = "content_manager", "Content Manager"
    TEACHER = "teacher", "Teacher"
    STUDENT = "student", "Student"
    PREMIUM_STUDENT = "premium_student", "Premium Student"


# Roles that may publish shared learning content (and use the Django admin for it).
STAFF_ROLES = {Role.SUPER_ADMIN, Role.ADMIN, Role.CONTENT_MANAGER}
ADMIN_ROLES = {Role.SUPER_ADMIN, Role.ADMIN}
# Roles that may write drafts and submit them for review (teachers cannot publish).
AUTHOR_ROLES = STAFF_ROLES | {Role.TEACHER}


class User(AbstractUser):
    # Email is optional so learners can register with a phone number only. NULL (not "") keeps uniqueness.
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=16, unique=True, null=True, blank=True, validators=[E164])
    display_name = models.CharField(max_length=120, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    phone_verified_at = models.DateTimeField(null=True, blank=True)
    deletion_requested_at = models.DateTimeField(null=True, blank=True, db_index=True)

    REQUIRED_FIELDS = ["email"]

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower() or None
        self.phone = (self.phone or "").strip() or None
        super().save(*args, **kwargs)

    GUEST_PREFIX = "guest-"

    @property
    def is_guest(self) -> bool:
        """Anonymous guest account (see GuestView): no e-mail, phone or password."""
        return self.username.startswith(self.GUEST_PREFIX) and not self.has_usable_password()             and not self.email and not self.phone

    # ------------------------------------------------------------------ roles
    @property
    def roles(self) -> set[str]:
        if not hasattr(self, "_roles_cache"):
            self._roles_cache = set(self.role_assignments.values_list("role", flat=True)) if self.pk else set()
        return self._roles_cache

    def has_role(self, *roles: str) -> bool:
        return self.is_superuser or bool(self.roles & set(roles))

    @property
    def is_admin_role(self) -> bool:
        return self.has_role(*ADMIN_ROLES)

    @property
    def can_publish(self) -> bool:
        """Approve, publish, archive and edit published content. A Django staff account without roles
        (created with createsuperuser / the admin) counts as a content manager."""
        return self.has_role(*STAFF_ROLES) or (self.is_staff and Role.TEACHER not in self.roles)

    @property
    def can_author(self) -> bool:
        """Write drafts and submit them for review."""
        return self.can_publish or self.has_role(Role.TEACHER)

    @property
    def can_manage_content(self) -> bool:
        return self.can_publish

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def phone_verified(self) -> bool:
        return self.phone_verified_at is not None

    def __str__(self):
        return self.display_name or self.username


class UserRole(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="role_assignments")
    role = models.CharField(max_length=20, choices=Role.choices, db_index=True)
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "role"], name="uniq_user_role")]

    def __str__(self):
        return f"{self.user} – {self.role}"


class LearningGoal(models.TextChoices):
    UNDERSTAND_SAUDIS = "understand_saudis", "Understand Saudi people"
    SPEAK_SAUDI = "speak_saudi", "Speak Saudi Arabic"
    UNDERSTAND_FUSHA = "understand_fusha", "Understand formal Arabic"
    WORK = "work", "Communicate at work"
    CULTURE = "culture", "Understand Saudi culture"
    READING = "reading", "Read and understand Arabic texts"


class InterfaceLanguage(models.TextChoices):
    BENGALI = "bn", "বাংলা"
    ENGLISH = "en", "English"
    ARABIC = "ar", "العربية"


def _avatar_path(instance, filename):
    return f"avatars/user_{instance.user_id}/{uuid.uuid4().hex}.jpg"


class UserProfile(TimeStampedModel):
    class ArabicLevel(models.TextChoices):
        ABSOLUTE_BEGINNER = "absolute_beginner", "Absolute beginner"
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    class EnglishLevel(models.TextChoices):
        NONE = "none", "None"
        BASIC = "basic", "Basic"
        GOOD = "good", "Good"

    class AddressForm(models.TextChoices):
        MASCULINE = "m", "Masculine"
        FEMININE = "f", "Feminine"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    photo = models.ImageField(upload_to=_avatar_path, null=True, blank=True)
    interface_language = models.CharField(max_length=2, choices=InterfaceLanguage.choices,
                                          default=InterfaceLanguage.BENGALI)
    address_form = models.CharField(
        max_length=1, choices=AddressForm.choices, default=AddressForm.MASCULINE,
        help_text="Grammatical gender the teacher uses when addressing the learner in Arabic.",
    )
    native_language = models.CharField(max_length=40, default="Bengali")
    nationality = models.CharField(max_length=60, default="Bangladeshi")
    current_country = models.CharField(max_length=60, default="Saudi Arabia")
    arabic_level = models.CharField(max_length=24, choices=ArabicLevel.choices, default=ArabicLevel.ABSOLUTE_BEGINNER)
    english_level = models.CharField(max_length=8, choices=EnglishLevel.choices, default=EnglishLevel.BASIC)
    goals = models.JSONField(default=list, blank=True)
    show_english = models.BooleanField(default=False, help_text="Show optional English translations.")
    show_harakat = models.BooleanField(default=True, help_text="Show Arabic vowel marks.")
    daily_target_minutes = models.PositiveSmallIntegerField(
        default=45, validators=[MinValueValidator(5), MaxValueValidator(240)]
    )
    speech_rate = models.FloatField(default=0.8, validators=[MinValueValidator(0.5), MaxValueValidator(1.5)])
    ai_difficulty = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="Adaptive difficulty used by the AI teacher (1 = absolute beginner).",
    )

    def clean(self):
        bad = [g for g in self.goals or [] if g not in set(LearningGoal.values)]
        if bad:
            raise ValidationError({"goals": f"Unknown goals: {bad}"})

    def __str__(self):
        return f"Profile of {self.user}"


class VerificationCode(models.Model):
    """Short numeric codes sent by email or SMS. Only an HMAC of the code is stored."""

    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        SMS = "sms", "SMS"

    class Purpose(models.TextChoices):
        VERIFY_EMAIL = "verify_email", "Verify email"
        VERIFY_PHONE = "verify_phone", "Verify phone"
        RESET_PASSWORD = "reset_password", "Reset password"
        LOGIN = "login", "One-time login"

    TTL = timedelta(minutes=10)
    MAX_ATTEMPTS = 5

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verification_codes")
    channel = models.CharField(max_length=5, choices=Channel.choices)
    purpose = models.CharField(max_length=16, choices=Purpose.choices)
    target = models.CharField(max_length=254, help_text="Email address or phone number the code was sent to.")
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["target", "purpose", "-created_at"])]

    @staticmethod
    def hash_code(purpose: str, target: str, code: str) -> str:
        msg = f"{purpose}:{target}:{code}".encode()
        return hmac.new(settings.SECRET_KEY.encode(), msg, hashlib.sha256).hexdigest()

    @classmethod
    def issue(cls, user, *, channel: str, purpose: str, target: str) -> tuple["VerificationCode", str]:
        code = f"{secrets.randbelow(10**6):06d}"
        cls.objects.filter(user=user, purpose=purpose, target=target, used_at__isnull=True).update(used_at=timezone.now())
        obj = cls.objects.create(user=user, channel=channel, purpose=purpose, target=target,
                                 code_hash=cls.hash_code(purpose, target, code), expires_at=timezone.now() + cls.TTL)
        return obj, code

    @property
    def is_usable(self) -> bool:
        return self.used_at is None and self.attempts < self.MAX_ATTEMPTS and self.expires_at > timezone.now()

    def check_code(self, code: str) -> bool:
        """Counts the attempt; marks the code used on success. Constant-time comparison."""
        if not self.is_usable:
            return False
        ok = hmac.compare_digest(self.code_hash, self.hash_code(self.purpose, self.target, (code or "").strip()))
        self.attempts += 1
        if ok:
            self.used_at = timezone.now()
        self.save(update_fields=["attempts", "used_at"])
        return ok
