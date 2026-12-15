"""Free Arabic text-to-speech API (/api/v1/tts/). Requests only queue work; the `tts_worker` process speaks."""
from decimal import Decimal

from django.http import FileResponse, Http404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from core.exceptions import error_response
from core.schema import errors

from . import service
from .models import Dialect, SpeechRequest, TTSAudio, TTSModelConfig, TTSVoice
from .providers import PROVIDERS, get_provider


class TTSRateThrottle(UserRateThrottle):
    scope = "tts"


class TTSVoiceSerializer(serializers.ModelSerializer):
    model = serializers.CharField(source="model.key")
    gender = serializers.CharField(source="public_gender", help_text="'unknown' unless a person confirmed it")

    class Meta:
        model = TTSVoice
        fields = ["voice_name", "display_name_ar", "display_name_en", "display_name_bn", "model", "language",
                  "dialect", "gender", "gender_verified", "quality_rating"]


class TTSModelSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    dialects = serializers.SerializerMethodField()

    class Meta:
        model = TTSModelConfig
        fields = ["key", "name", "version", "license", "source_url", "enabled", "experimental", "dialects", "status"]

    def get_status(self, obj) -> dict:
        if obj.key not in PROVIDERS:
            return {"installed": False, "ready": False, "detail": "unknown"}
        return get_provider(obj.key).get_model_status()

    def get_dialects(self, obj) -> list[str]:
        return get_provider(obj.key).get_supported_dialects() if obj.key in PROVIDERS else []


class TTSAudioSerializer(serializers.ModelSerializer):
    voice = serializers.CharField(source="voice.voice_name")
    audio_url = serializers.SerializerMethodField()

    class Meta:
        model = TTSAudio
        fields = ["id", "status", "text", "dialect", "voice", "speed", "format", "duration_s", "tashkeel",
                  "diacritized", "audio_url", "error", "created_at", "finished_at"]

    def get_audio_url(self, obj) -> str | None:
        return service.audio_url(self.context.get("request"), obj)


class TTSGenerateSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=5000, trim_whitespace=True)
    dialect = serializers.ChoiceField(choices=Dialect.choices, default=Dialect.MSA)
    voice = serializers.CharField(required=False, allow_blank=True, max_length=60)
    speed = serializers.DecimalField(max_digits=3, decimal_places=2, min_value=Decimal("0.70"),
                                     max_value=Decimal("1.30"), default=Decimal("1.00"))
    save_history = serializers.BooleanField(default=True, help_text="False for typing practice words")


class TTSHistorySerializer(serializers.ModelSerializer):
    audio = TTSAudioSerializer()

    class Meta:
        model = SpeechRequest
        fields = ["id", "created_at", "audio"]


@extend_schema(tags=["tts"])
class VoiceListView(generics.ListAPIView):
    """Voices learners can use. Gender is shown only when a person verified it."""

    permission_classes = [permissions.AllowAny]
    serializer_class = TTSVoiceSerializer
    pagination_class = None
    queryset = TTSVoice.objects.select_related("model").filter(enabled=True, verified=True, model__enabled=True)


@extend_schema(tags=["tts"])
class ModelListView(generics.ListAPIView):
    """Installed and planned speech models with their real status (experimental ones included)."""

    permission_classes = [permissions.AllowAny]
    serializer_class = TTSModelSerializer
    pagination_class = None
    queryset = TTSModelConfig.objects.all()


@extend_schema(tags=["tts"], responses={200: inline_serializer("TTSHealth", {
    "ready": serializers.BooleanField(), "model": serializers.CharField(), "model_installed": serializers.BooleanField(),
    "worker_running": serializers.BooleanField(), "worker_last_seen": serializers.CharField(allow_null=True),
    "queued": serializers.IntegerField()})})
class HealthView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        provider = get_provider("tiny_voca")
        installed = provider.get_model_status()["installed"]
        worker = service.worker_status()
        return Response({"ready": installed and worker["running"], "model": provider.version,
                         "model_installed": installed, "worker_running": worker["running"],
                         "worker_last_seen": worker["last_seen"], "queued": service.queue_length()})


@extend_schema(tags=["tts"], request=TTSGenerateSerializer,
               responses={200: TTSAudioSerializer, 202: TTSAudioSerializer, **errors(400, 429)})
class GenerateView(APIView):
    """Arabic text → speech. 200 when the audio already exists (cache), otherwise 202: poll jobs/{id}/."""

    def post(self, request):
        ser = TTSGenerateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        voice = data.get("voice") or None
        try:
            key = service.prepare(data["text"], data["dialect"], voice, data["speed"])[3]
            # Only new audio counts against THROTTLE_TTS: replaying something already made costs nothing.
            if not service.is_ready(key):
                throttle = TTSRateThrottle()
                if not throttle.allow_request(request, self):
                    wait = int(throttle.wait() or 60)
                    return error_response("throttled", 429, retry_after=wait,
                                          message_bn=f"অনেক নতুন অডিও চাওয়া হয়েছে। {wait // 60 + 1} মিনিট পরে আবার চেষ্টা করুন।")
            audio, _ = service.request_speech(request.user, data["text"], dialect=data["dialect"], voice_name=voice,
                                              speed=data["speed"], history=data["save_history"])
        except service.SpeechError as exc:
            return error_response(exc.code, exc.status, message_bn=exc.message_bn)
        body = TTSAudioSerializer(audio, context={"request": request}).data
        return Response(body, status=200 if audio.status == TTSAudio.Status.DONE else 202)


@extend_schema(tags=["tts"], responses={200: TTSAudioSerializer, **errors(404)})
class JobView(generics.RetrieveAPIView):
    """Status of audio the learner asked for (only their own; staff see all)."""

    serializer_class = TTSAudioSerializer

    def get_queryset(self):
        qs = TTSAudio.objects.select_related("voice")
        if getattr(self, "swagger_fake_view", False) or self.request.user.is_staff:
            return qs
        return qs.filter(requests__user=self.request.user).distinct()


@extend_schema(tags=["tts"])
class HistoryView(generics.ListAPIView):
    serializer_class = TTSHistorySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SpeechRequest.objects.none()
        return SpeechRequest.objects.filter(user=self.request.user).select_related("audio__voice")


class AudioFileView(APIView):
    """The WAV file behind a signed link (no login header needed, so <audio src> works)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(tags=["tts"], responses={(200, "audio/wav"): bytes, **errors(404)})
    def get(self, request, token):
        audio = service.audio_from_token(token)
        if audio is None or not audio.file:
            raise Http404
        response = FileResponse(audio.file.open("rb"), content_type="audio/wav")
        response["Cache-Control"] = "private, max-age=86400"
        response["X-Content-Type-Options"] = "nosniff"
        return response
