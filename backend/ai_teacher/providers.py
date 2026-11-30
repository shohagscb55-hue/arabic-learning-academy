"""Configurable AI provider layer. API keys are read from the server environment only."""
import logging
from dataclasses import dataclass

from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class AIReply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    refused: bool = False
    used_fallback: bool = False


class AIProviderError(Exception):
    """Raised with a Bengali message that is safe to show to the learner."""

    def __init__(self, message_bn: str, *, retryable: bool = False, status: int = 502, code: str = "ai_provider_error",
                 model: str = ""):
        super().__init__(message_bn)
        self.message_bn = message_bn
        self.retryable = retryable
        self.status = status
        self.code = code
        self.model = model


class BaseProvider:
    name = "base"

    def generate(self, *, system_blocks: list[dict], messages: list[dict]) -> AIReply:
        raise NotImplementedError


class AnthropicProvider(BaseProvider):
    """Claude via the official Anthropic SDK (server side only)."""

    name = "anthropic"

    def __init__(self):
        import anthropic  # imported lazily so the mock provider works without the package configured

        self._anthropic = anthropic
        self.client = anthropic.Anthropic(timeout=120.0, max_retries=2)  # reads ANTHROPIC_API_KEY
        self.model = settings.AI_MODEL

    def generate(self, *, system_blocks, messages):
        """Primary model first; if it is overloaded / down, one more try on AI_FALLBACK_MODEL."""
        try:
            return self._generate(self.model, system_blocks, messages)
        except AIProviderError as exc:
            fallback = settings.AI_FALLBACK_MODEL
            if not (exc.retryable and exc.status != 429 and fallback and fallback != self.model):
                raise
            logger.warning("AI primary model %s failed (%s); trying fallback %s", self.model, exc.status, fallback)
            reply = self._generate(fallback, system_blocks, messages)
            reply.used_fallback = True
            return reply

    def _generate(self, model, system_blocks, messages):
        a = self._anthropic
        kwargs = dict(
            model=model,
            max_tokens=settings.AI_MAX_TOKENS,
            system=system_blocks,
            messages=messages,
            thinking={"type": "adaptive"},
            output_config={"effort": settings.AI_EFFORT},
        )
        if settings.AI_SERVER_FALLBACKS:
            # On a safety-classifier decline the API re-runs the turn on a suitable fallback model.
            kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        try:
            with self.client.beta.messages.stream(**kwargs) as stream:
                msg = stream.get_final_message()
        except a.AuthenticationError:
            logger.error("Anthropic authentication failed - check ANTHROPIC_API_KEY")
            raise AIProviderError("AI শিক্ষক এখন চালু নেই (কনফিগারেশন সমস্যা)। অ্যাডমিনকে জানান।", status=503)
        except a.RateLimitError:
            raise AIProviderError("AI শিক্ষক এখন ব্যস্ত। এক মিনিট পরে আবার চেষ্টা করুন।", retryable=True, status=429)
        except a.BadRequestError as exc:
            logger.error("Anthropic bad request: %s", exc)
            raise AIProviderError("AI শিক্ষক এই অনুরোধটি বুঝতে পারেনি। অন্যভাবে লিখে দেখুন।", status=400)
        except a.APIStatusError as exc:
            logger.warning("Anthropic API error %s", exc.status_code)
            raise AIProviderError("AI শিক্ষকের সার্ভারে সমস্যা হয়েছে। একটু পরে চেষ্টা করুন।",
                                  retryable=exc.status_code >= 500, status=502, model=model)
        except a.APIConnectionError:
            raise AIProviderError("ইন্টারনেট সংযোগে সমস্যা। একটু পরে চেষ্টা করুন।", retryable=True, model=model)

        usage = msg.usage
        counts = dict(input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                      cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
                      cache_write_tokens=getattr(usage, "cache_creation_input_tokens", 0) or 0, model=msg.model)
        if msg.stop_reason == "refusal":
            return AIReply(text="দুঃখিত, এই প্রশ্নের উত্তর দিতে পারছি না। চলুন আরবি শেখায় ফিরে যাই — "
                                "আপনি কোন বিষয়টি শিখতে চান?", refused=True, **counts)
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        if msg.stop_reason == "max_tokens":
            text += "\n\n…(উত্তরটি খুব বড় হয়ে গেছে। “চালিয়ে যান” লিখুন।)"
        return AIReply(text=text, **counts)


class MockProvider(BaseProvider):
    """Deterministic offline teacher used in tests and when no API key is configured."""

    name = "mock"

    def generate(self, *, system_blocks, messages):
        last = messages[-1]["content"] if messages else ""
        if isinstance(last, list):
            last = " ".join(b.get("text", "") for b in last if isinstance(b, dict))
        text = (
            "আসসালামু আলাইকুম! আমি আপনার আরবি শিক্ষক (পরীক্ষামূলক মোড — আসল AI এখনো চালু করা হয়নি)।\n\n"
            "السَّلَامُ عَلَيْكُمْ\n"
            "উচ্চারণ: আস-সালামু আলাইকুম\n"
            "অর্থ: আপনার উপর শান্তি বর্ষিত হোক।\n\n"
            f"আপনি লিখেছেন: “{str(last)[:200]}”\n\n"
            "এখন আপনি বলুন: وَعَلَيْكُمُ السَّلَامُ (ওয়া আলাইকুমুস সালাম)"
        )
        return AIReply(text=text, input_tokens=0, output_tokens=0, model="mock")


PROVIDERS = {"anthropic": AnthropicProvider, "mock": MockProvider}


def get_provider() -> BaseProvider:
    cls = PROVIDERS.get(settings.AI_PROVIDER)
    if cls is None:
        raise AIProviderError("AI প্রোভাইডার ঠিকমতো সেট করা হয়নি।", status=503)
    return cls()
