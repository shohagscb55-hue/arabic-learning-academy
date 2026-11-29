"""Bengali messages for Django's password validators (Django ships no Bengali translation for them)."""
from django.core.exceptions import ValidationError

BN = {
    "password_too_short": "পাসওয়ার্ড খুব ছোট। কমপক্ষে {min_length} অক্ষর দিন।",
    "password_too_common": "এই পাসওয়ার্ডটি খুব সাধারণ, সহজে অনুমান করা যায়। অন্য পাসওয়ার্ড দিন।",
    "password_entirely_numeric": "পাসওয়ার্ড শুধু সংখ্যা দিয়ে হতে পারবে না। অক্ষরও যোগ করুন।",
    "password_too_similar": "পাসওয়ার্ড আপনার নাম/ইমেইলের সাথে খুব মিল। অন্য পাসওয়ার্ড দিন।",
}


def bengali_messages(exc: ValidationError) -> list[str]:
    out = []
    for err in exc.error_list:
        template = BN.get(err.code)
        out.append(template.format(**(err.params or {})) if template else " ".join(err.messages))
    return out
