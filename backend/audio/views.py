"""Audio engine API: server speech-to-text and the TTS job queue (content roles)."""
from django.conf import settings
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, parsers, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_response
from core.schema import errors
from core.throttles import STTRateThrottle

from . import jobs, stt
from .models import TTSJob
from .services import KINDS

ALLOWED_AUDIO = {"webm", "ogg", "mp3", "m4a", "wav", "mp4"}


class TranscribeSerializer(serializers.Serializer):
    audio = serializers.FileField()


@extend_schema(tags=["audio"], request={"multipart/form-data": TranscribeSerializer},
               responses={200: inline_serializer("TranscribeResult", {
                   "text": serializers.CharField(), "provider": serializers.CharField()}), **errors(400, 429, 502, 503)})
class TranscribeView(APIView):
    """Speech-to-text for browsers without built-in recognition. Short Arabic recordings only."""

    parser_classes = [parsers.MultiPartParser]
    throttle_classes = [STTRateThrottle]

    def post(self, request):
        if not stt.configured_providers():
            return error_response("stt_unavailable", 503, message_bn="সার্ভারে কথা চেনার ব্যবস্থা চালু নেই। "
                                  "Chrome ব্রাউজার ব্যবহার করুন অথবা লিখে উত্তর দিন।")
        ser = TranscribeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        f = ser.validated_data["audio"]
        ext = (f.name.rsplit(".", 1)[-1] if "." in f.name else "").lower()
        if ext not in ALLOWED_AUDIO:
            return error_response("validation_error", 400, message_bn="অডিও ফাইলের ধরন সমর্থিত নয়।",
                                  fields={"audio": ["webm, ogg, mp3, m4a বা wav ফাইল দিন।"]})
        if f.size > settings.STT_MAX_UPLOAD_MB * 1024 * 1024:
            return error_response("validation_error", 400, message_bn="রেকর্ডিং খুব বড়। ছোট করে বলুন।",
                                  fields={"audio": [f"সর্বোচ্চ {settings.STT_MAX_UPLOAD_MB} MB।"]})
        try:
            result = stt.transcribe(f.read(), filename=f.name, content_type=f.content_type or "application/octet-stream")
        except stt.STTError:
            return error_response("stt_unavailable", 503, message_bn="এই মুহূর্তে কথা চেনা যাচ্ছে না। "
                                  "আবার চেষ্টা করুন অথবা লিখে উত্তর দিন।", retryable=True)
        return Response({"text": result.text, "provider": result.provider})


class TTSJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = TTSJob
        fields = ["id", "kind", "object_id", "text", "provider", "voice_id", "status", "attempts", "last_error",
                  "run_after", "audio", "characters", "created_at", "finished_at"]


class EnqueueSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=list(KINDS))
    object_id = serializers.IntegerField(min_value=1)


class IsContentRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.can_manage_content)


@extend_schema(tags=["audio"])
class TTSJobViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """The text-to-speech queue (content roles). Jobs are processed by `manage.py run_tts_jobs`."""

    queryset = TTSJob.objects.all()
    serializer_class = TTSJobSerializer
    permission_classes = [IsContentRole]
    filterset_fields = ["status", "kind", "provider"]

    @extend_schema(request=EnqueueSerializer, responses={201: TTSJobSerializer, 200: TTSJobSerializer, **errors(400, 404)})
    @action(detail=False, methods=["post"])
    def enqueue(self, request):
        ser = EnqueueSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        model = KINDS[ser.validated_data["kind"]][0]
        obj = model.objects.filter(pk=ser.validated_data["object_id"]).first()
        if obj is None:
            return error_response("not_found", 404, message_bn="শব্দ বা বাক্যটি পাওয়া যায়নি।")
        queued = jobs.enqueue(ser.validated_data["kind"], obj, requested_by=request.user)
        ident = jobs.provider_identity()
        job = TTSJob.objects.get(kind=ser.validated_data["kind"], object_id=obj.pk, provider=ident.name,
                                 voice_id=ident.voice_id)
        return Response(TTSJobSerializer(job).data, status=status.HTTP_201_CREATED if queued else status.HTTP_200_OK)
