import re

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.arabic import normalize_arabic
from core.exceptions import error_response
from core.throttles import YouTubeRateThrottle
from vocabulary.models import Vocabulary

from . import youtube
from .models import VideoProgress, VideoResource, VideoWord
from .serializers import VideoProgressSerializer, VideoResourceSerializer, VideoWordSerializer
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema

from core.schema import errors

_ARABIC_WORD = re.compile(r"[ء-يً-ْٰٱ]+")


class VideoResourceViewSet(viewsets.ModelViewSet):
    """Shared library (staff-curated) + videos each learner adds privately."""

    queryset = VideoResource.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = VideoResourceSerializer
    filterset_fields = ["level", "category", "topic"]
    search_fields = ["title", "channel", "topic", "notes_bn"]

    def get_queryset(self):
        user = self.request.user
        qs = VideoResource.objects.filter(Q(added_by__isnull=True) | Q(added_by=user))
        flt = self.request.query_params.get("filter")
        if flt == "favorites":
            qs = qs.filter(progress__user=user, progress__favorite=True)
        elif flt == "watched":
            qs = qs.filter(progress__user=user, progress__watched=True)
        elif flt == "unwatched":
            watched_ids = VideoProgress.objects.filter(user=user, watched=True).values("video_id")
            qs = qs.exclude(id__in=watched_ids)
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["progress"] = {p.video_id: p for p in VideoProgress.objects.filter(user=self.request.user)}
        return ctx

    def perform_create(self, serializer):
        shared = self.request.user.is_staff and self.request.data.get("shared") in (True, "true", "1")
        try:
            with transaction.atomic():
                serializer.save(added_by=None if shared else self.request.user)
        except IntegrityError:
            raise ValidationError({"video_url": "এই ভিডিওটি আগেই যোগ করা হয়েছে।"})

    def _check_owner(self, video):
        if not (self.request.user.is_staff or video.added_by_id == self.request.user.id):
            raise PermissionDenied("শুধু নিজের যোগ করা ভিডিও পরিবর্তন করা যায়।")

    def perform_update(self, serializer):
        self._check_owner(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._check_owner(instance)
        instance.delete()

    @action(detail=True, methods=["post"])
    def progress(self, request, pk=None):
        video = self.get_object()
        prog, _ = VideoProgress.objects.get_or_create(user=request.user, video=video)
        ser = VideoProgressSerializer(prog, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        if ser.validated_data.get("watched") and not prog.watched:
            prog.watched_at = timezone.now()
        ser.save()
        return Response(ser.data)

    @action(detail=True, methods=["get"])
    def transcript_words(self, request, pk=None):
        """Unique Arabic words from the manually entered transcript, matched against known vocabulary."""
        video = self.get_object()
        seen, words = set(), []
        for token in _ARABIC_WORD.findall(video.transcript):
            plain = normalize_arabic(token)
            if len(plain) < 2 or plain in seen:
                continue
            seen.add(plain)
            words.append({"arabic": token, "plain": plain})
        known = {v.arabic_plain: v for v in Vocabulary.objects.filter(arabic_plain__in=seen)}
        saved = set(VideoWord.objects.filter(user=request.user, video=video).values_list("arabic", flat=True))
        for w in words:
            v = known.get(w["plain"])
            w["known"] = {"id": v.id, "meaning_bn": v.meaning_bn, "pronunciation_bn": v.pronunciation_bn} if v else None
            w["saved"] = w["arabic"] in saved
        return Response({"count": len(words), "words": words[:500]})


class VideoWordViewSet(viewsets.ModelViewSet):
    queryset = VideoWord.objects.none()  # for schema generation; get_queryset() scopes per user
    serializer_class = VideoWordSerializer
    filterset_fields = ["video"]
    pagination_class = None

    def get_queryset(self):
        return VideoWord.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        video = serializer.validated_data["video"]
        if video.added_by_id not in (None, self.request.user.id):
            raise PermissionDenied()
        try:
            with transaction.atomic():
                serializer.save(user=self.request.user)
        except IntegrityError:
            raise ValidationError({"arabic": "শব্দটি আগেই তালিকায় আছে।"})


@extend_schema(tags=["videos"], responses={200: OpenApiTypes.OBJECT, **errors(400, 502, 503)}, parameters=[
    OpenApiParameter("q", str, required=True), OpenApiParameter("page_token", str)])
class YouTubeSearchView(APIView):
    throttle_classes = [YouTubeRateThrottle]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        if not q:
            raise ValidationError({"q": "কী খুঁজতে চান লিখুন।"})
        if len(q) > 200:
            raise ValidationError({"q": "খোঁজার লেখা খুব বড়।"})
        try:
            data = youtube.search(q, page_token=request.query_params.get("page_token", ""))
        except youtube.YouTubeNotConfigured:
            return error_response("youtube_not_configured", status.HTTP_503_SERVICE_UNAVAILABLE,
                                  message_bn=("YouTube সার্চ চালু নেই। অ্যাডমিনকে YOUTUBE_API_KEY সেট করতে হবে। "
                               "আপাতত ভিডিওর লিংক দিয়ে যোগ করতে পারেন।"))
        except youtube.YouTubeError:
            return error_response("youtube_unavailable", status.HTTP_502_BAD_GATEWAY,
                                  message_bn="YouTube থেকে ফল আনা যায়নি। পরে চেষ্টা করুন।")
        return Response(data)
