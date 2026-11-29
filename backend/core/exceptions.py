"""One error format for every API response:

    {"error": {"code": "validation_error", "message": "...", "message_bn": "...", "fields": {...}}}

`code` is stable and meant for client logic; `message_bn` is shown to learners; `fields` only appears for
validation errors (field name -> list of messages; "non_field_errors" for the rest).
"""
import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("api")

DEFAULT_BN = {
    400: "তথ্যে ভুল আছে। অনুগ্রহ করে আবার দেখুন।",
    401: "আপনাকে আবার লগইন করতে হবে।",
    403: "এই কাজের অনুমতি আপনার নেই।",
    404: "খুঁজে পাওয়া যায়নি।",
    405: "এই পদ্ধতি অনুমোদিত নয়।",
    409: "এই কাজটি এখন করা যাচ্ছে না।",
    413: "ফাইলটি খুব বড়।",
    415: "এই ধরনের ফাইল বা তথ্য গ্রহণযোগ্য নয়।",
    429: "খুব দ্রুত অনুরোধ পাঠানো হচ্ছে। একটু পরে আবার চেষ্টা করুন।",
    500: "সার্ভারে সমস্যা হয়েছে। একটু পরে আবার চেষ্টা করুন।",
    502: "বাইরের সেবার সাথে যোগাযোগে সমস্যা হয়েছে।",
    503: "এই সেবাটি এখন চালু নেই।",
}

CODES = {
    exceptions.ValidationError: "validation_error",
    exceptions.ParseError: "parse_error",
    exceptions.AuthenticationFailed: "authentication_failed",
    exceptions.NotAuthenticated: "not_authenticated",
    exceptions.PermissionDenied: "permission_denied",
    exceptions.NotFound: "not_found",
    exceptions.MethodNotAllowed: "method_not_allowed",
    exceptions.UnsupportedMediaType: "unsupported_media_type",
    exceptions.Throttled: "throttled",
    Http404: "not_found",                       # DRF converts these Django exceptions,
    DjangoPermissionDenied: "permission_denied",  # but `exc` here is still the original
}


def error_body(code: str, *, status_code: int, message: str = "", message_bn: str = "", fields=None, **extra) -> dict:
    err = {"code": code, "message": message or code.replace("_", " ").capitalize(),
           "message_bn": message_bn or DEFAULT_BN.get(status_code, DEFAULT_BN[500])}
    if fields:
        err["fields"] = fields
    err.update(extra)
    return {"error": err}


def error_response(code: str, status_code: int, *, message_bn: str = "", message: str = "", fields=None,
                   **extra) -> Response:
    """For views that return an error themselves (instead of raising)."""
    return Response(error_body(code, status_code=status_code, message=message, message_bn=message_bn,
                               fields=fields, **extra), status=status_code)


class APIError(exceptions.APIException):
    """Raise anywhere in a view: `raise APIError("sms_unavailable", 503, message_bn=...)`."""

    def __init__(self, code: str, status_code: int, *, message_bn: str = "", message: str = "", **extra):
        super().__init__(detail=message or code)
        self.status_code = status_code
        self.error_code = code
        self.message_bn = message_bn
        self.extra = extra


def _fields(detail) -> dict:
    if isinstance(detail, dict):
        return {k: [str(m) for m in (v if isinstance(v, list) else [v])] if not isinstance(v, dict) else _fields(v)
                for k, v in detail.items()}
    if isinstance(detail, list):
        return {"non_field_errors": [str(m) for m in detail]}
    return {"non_field_errors": [str(detail)]}


def _first_message(fields: dict) -> str:
    for value in fields.values():
        if isinstance(value, list) and value:
            return value[0]
        if isinstance(value, dict):
            return _first_message(value)
    return ""


def api_exception_handler(exc, context):
    if isinstance(exc, APIError):
        return Response(error_body(exc.error_code, status_code=exc.status_code, message=str(exc.detail),
                                   message_bn=exc.message_bn, **exc.extra), status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        view = context.get("view")
        logger.exception("Unhandled API error in %s", view.__class__.__name__ if view else "?")
        return Response(error_body("server_error", status_code=500), status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    code = next((c for cls, c in CODES.items() if isinstance(exc, cls)), "error")
    if isinstance(exc, exceptions.ValidationError):
        fields = _fields(response.data)
        # Our serializers write learner-facing messages in Bengali, so the first one is the best summary.
        body = error_body(code, status_code=response.status_code, message="Invalid input.",
                          message_bn=_first_message(fields) or DEFAULT_BN[400], fields=fields)
    else:
        detail = response.data.get("detail", "") if isinstance(response.data, dict) else ""
        extra = {"retry_after": int(exc.wait)} if isinstance(exc, exceptions.Throttled) and exc.wait else {}
        # Custom Bengali text passed to PermissionDenied("...") etc. is kept for learners.
        custom_bn = str(detail) if detail and any("ঀ" <= ch <= "৿" for ch in str(detail)) else ""
        body = error_body(code, status_code=response.status_code, message=str(detail) if not custom_bn else "",
                          message_bn=custom_bn, **extra)
    response.data = body
    return response
