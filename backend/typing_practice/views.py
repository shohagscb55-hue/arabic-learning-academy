"""Arabic typing practice API (/api/v1/typing/)."""
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_response
from core.schema import errors

from .lookup import lookup
from .models import ArabicLetter
from .serializers import ArabicLetterSerializer


@extend_schema(tags=["typing"])
class LetterListView(generics.ListAPIView):
    """Every typeable character: letters, hamza forms / special letters and diacritics, with audio links.

    The page loads this once and keeps the audio in memory, so typing never waits for the network.
    """

    permission_classes = [permissions.AllowAny]
    serializer_class = ArabicLetterSerializer
    pagination_class = None
    queryset = ArabicLetter.objects.filter(is_active=True)


WORD_MATCH = inline_serializer("TypingWordMatch", {
    "kind": serializers.ChoiceField(choices=["vocabulary", "expression"]), "id": serializers.IntegerField(),
    "arabic": serializers.CharField(help_text="The academy's spelling, with tashkeel"),
    "pronunciation_bn": serializers.CharField(), "meaning_bn": serializers.CharField(),
    "register": serializers.CharField(help_text="fusha, saudi or both"),
    "exact": serializers.BooleanField(help_text="False when found only without الـ / with another alif form"),
    "audio_url": serializers.CharField(allow_null=True, help_text="Stored recording, if any"),
}, allow_null=True)


@extend_schema(tags=["typing"], parameters=[OpenApiParameter("q", str, required=True, description="One Arabic word")],
               responses={200: inline_serializer("TypingWordLookup", {"word": serializers.CharField(),
                                                                       "match": WORD_MATCH}), **errors(400)})
class WordLookupView(APIView):
    """Meaning and Bengali pronunciation of a typed word from the academy's own word lists (harakat ignored)."""

    def get(self, request):
        word = (request.query_params.get("q") or "").strip()[:60]
        if not word:
            return error_response("validation_error", 400, message_bn="একটি আরবি শব্দ দিন।")
        return Response({"word": word, "match": lookup(word, request.user)})
