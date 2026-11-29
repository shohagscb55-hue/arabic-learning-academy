"""Finding users by the identifier they type at login: email, phone (E.164) or username."""
import re
import secrets

from django.contrib.auth import get_user_model
from django.utils.text import slugify

User = get_user_model()
_PHONE = re.compile(r"^\+?[0-9][0-9 ()\-]{6,20}$")


def normalize_phone(value: str) -> str | None:
    """Returns +<digits> for inputs like '+966 5x xxx xxxx' or '00966…'. Local numbers without a country
    code are rejected — the client must send the international form."""
    raw = (value or "").strip()
    if not _PHONE.match(raw):
        return None
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    elif not raw.startswith("+"):
        return None
    if not 8 <= len(digits) <= 15 or digits.startswith("0"):
        return None
    return f"+{digits}"


def find_user(identifier: str):
    value = (identifier or "").strip()
    if not value:
        return None
    if "@" in value:
        return User.objects.filter(email__iexact=value).first()
    phone = normalize_phone(value)
    if phone:
        return User.objects.filter(phone=phone).first()
    return User.objects.filter(username__iexact=value).first()


def unique_username(seed: str) -> str:
    base = (slugify(seed.split("@")[0]) or "learner").replace("-", "_")[:20]
    candidate = base
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = f"{base}_{secrets.token_hex(2)}"
    return candidate
