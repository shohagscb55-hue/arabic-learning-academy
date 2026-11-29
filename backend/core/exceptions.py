import logging

from rest_framework.views import exception_handler

logger = logging.getLogger("api")

# Short Bengali messages so the learner understands errors without English.
BN_MESSAGES = {
    400: "তথ্যে ভুল আছে। অনুগ্রহ করে আবার দেখুন।",
    401: "আপনাকে আবার লগইন করতে হবে।",
    403: "এই কাজের অনুমতি আপনার নেই।",
    404: "খুঁজে পাওয়া যায়নি।",
    405: "এই পদ্ধতি অনুমোদিত নয়।",
    429: "খুব দ্রুত অনুরোধ পাঠানো হচ্ছে। একটু পরে আবার চেষ্টা করুন।",
}


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error in %s", context.get("view").__class__.__name__)
        return None
    if isinstance(response.data, dict):
        response.data.setdefault("message_bn", BN_MESSAGES.get(response.status_code, "একটি সমস্যা হয়েছে।"))
    else:
        response.data = {"errors": response.data, "message_bn": BN_MESSAGES.get(response.status_code, "একটি সমস্যা হয়েছে।")}
    return response
