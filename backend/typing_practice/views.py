"""Arabic typing practice API (/api/v1/typing/)."""
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions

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
