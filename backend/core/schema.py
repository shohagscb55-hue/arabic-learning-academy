"""Shared OpenAPI components (documentation only; runtime responses are built elsewhere)."""
from drf_spectacular.utils import OpenApiResponse, inline_serializer
from rest_framework import serializers


class ErrorDetailSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="Stable machine-readable code, e.g. validation_error, invalid_code")
    message = serializers.CharField()
    message_bn = serializers.CharField(help_text="Bengali message to show to the learner")
    fields = serializers.DictField(child=serializers.ListField(child=serializers.CharField()), required=False)
    retry_after = serializers.IntegerField(required=False, help_text="Seconds, for 429 responses")


class ErrorSerializer(serializers.Serializer):
    error = ErrorDetailSerializer()


class MessageSerializer(serializers.Serializer):
    message_bn = serializers.CharField()


def errors(*codes: int) -> dict:
    """responses={...} entries for the given HTTP error statuses."""
    return {code: OpenApiResponse(ErrorSerializer, description="Error (see `error.code`)") for code in codes}


GRADE_RESULT = inline_serializer("GradeResult", {
    "is_correct": serializers.BooleanField(),
    "feedback_bn": serializers.CharField(),
    "explanation_bn": serializers.CharField(),
    "correct_answers": serializers.ListField(child=serializers.CharField()),
    "near_miss": serializers.BooleanField(),
})


def responses_always_have_all_fields(result, generator, request, public):
    """Postprocessing hook: DRF serializers always include every declared field in *responses*, but the
    schema marks fields that have model defaults as optional. That would force clients to treat them as
    possibly missing. Request components (…Request, Patched…) keep their real optionality."""
    for name, schema in result.get("components", {}).get("schemas", {}).items():
        if name.endswith("Request") or name.startswith("Patched") or "properties" not in schema:
            continue
        if name in ("ErrorDetail",):  # `fields` / `retry_after` really are optional there
            continue
        schema["required"] = sorted(schema["properties"])
    return result
