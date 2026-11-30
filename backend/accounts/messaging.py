"""Delivering verification codes by email or SMS.

Email uses Django's email backend (console in development, SMTP in production via env).
SMS goes through a provider adapter; in development the 'console' provider writes the code to the
server log. In production phone codes are disabled until a real provider is configured.
"""
import logging
import smtplib

from django.conf import settings
from django.core.mail import send_mail

from .models import VerificationCode

logger = logging.getLogger(__name__)

SUBJECTS = {
    VerificationCode.Purpose.VERIFY_EMAIL: "আপনার ইমেইল যাচাইয়ের কোড",
    VerificationCode.Purpose.RESET_PASSWORD: "পাসওয়ার্ড রিসেটের কোড",
    VerificationCode.Purpose.LOGIN: "লগইনের কোড",
    VerificationCode.Purpose.VERIFY_PHONE: "মোবাইল যাচাইয়ের কোড",
}


class DeliveryUnavailable(Exception):
    """Raised when the requested channel has no configured provider (or the provider failed)."""

    def __init__(self, message="", channel=VerificationCode.Channel.SMS):
        super().__init__(message)
        self.channel = channel


def email_available() -> bool:
    """False when production SMTP has no host: sending would fail on every request."""
    return not settings.EMAIL_BACKEND.endswith("smtp.EmailBackend") or bool(settings.EMAIL_HOST)


def sms_available() -> bool:
    """Only the development console provider exists so far; a real SMS adapter will be added once the
    owner chooses a provider that covers +966 and +880."""
    return settings.SMS_PROVIDER == "console" and settings.DEBUG


def _body(code: str) -> str:
    return (f"আরবি একাডেমি: আপনার কোড {code}\n"
            f"কোডটি ১০ মিনিট পর্যন্ত কাজ করবে। আপনি অনুরোধ না করে থাকলে এই বার্তাটি উপেক্ষা করুন।")


def deliver(code_obj: VerificationCode, code: str) -> None:
    if code_obj.channel == VerificationCode.Channel.EMAIL:
        if not email_available():
            raise DeliveryUnavailable("Email is not configured (EMAIL_HOST).", channel=code_obj.channel)
        try:
            send_mail(SUBJECTS.get(code_obj.purpose, "আরবি একাডেমি কোড"), _body(code), settings.DEFAULT_FROM_EMAIL,
                      [code_obj.target], fail_silently=False)
        except (smtplib.SMTPException, OSError) as exc:
            logger.error("Email delivery failed (%s): %s", code_obj.purpose, exc)
            raise DeliveryUnavailable("Email delivery failed.", channel=code_obj.channel) from exc
        return
    provider = settings.SMS_PROVIDER
    if provider == "console" and settings.DEBUG:
        logger.warning("[DEV SMS] to %s: code %s (%s)", code_obj.target, code, code_obj.purpose)
        return
    raise DeliveryUnavailable("SMS provider is not configured.")
