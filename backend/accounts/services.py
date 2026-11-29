from datetime import timedelta

from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .messaging import DeliveryUnavailable, deliver, sms_available
from .models import VerificationCode

RESEND_COOLDOWN = timedelta(seconds=60)
HOURLY_LIMIT = 5


class CodeRateLimited(Exception):
    pass


def send_code(user, *, channel: str, purpose: str, target: str) -> VerificationCode:
    """Issues and delivers a code. Enforces a 60 s cooldown and 5 codes/hour per target and purpose."""
    if channel == VerificationCode.Channel.SMS and not sms_available():
        raise DeliveryUnavailable("SMS provider is not configured.")
    now = timezone.now()
    recent = VerificationCode.objects.filter(target=target, purpose=purpose, created_at__gte=now - timedelta(hours=1))
    if recent.filter(created_at__gte=now - RESEND_COOLDOWN).exists() or recent.count() >= HOURLY_LIMIT:
        raise CodeRateLimited()
    obj, code = VerificationCode.issue(user, channel=channel, purpose=purpose, target=target)
    deliver(obj, code)
    return obj


def latest_code(user, *, purpose: str, target: str) -> VerificationCode | None:
    return VerificationCode.objects.filter(user=user, purpose=purpose, target=target, used_at__isnull=True).first()


def tokens_for(user) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def logout_everywhere(user) -> int:
    """Blacklists every refresh token the user holds (password reset, account deletion)."""
    count = 0
    for token in OutstandingToken.objects.filter(user=user):
        _, created = BlacklistedToken.objects.get_or_create(token=token)
        count += int(created)
    return count
