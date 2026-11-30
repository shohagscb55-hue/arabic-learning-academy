"""AI usage ledger, cost estimates and quotas.

Every call to the AI provider writes one AIUsage row (also failed and refused calls), so the team can see
cost per learner and per day. Quotas are checked before calling the provider:

- per learner per day: number of messages and estimated cost, by tier (free / premium)
- whole site per calendar month: AI_MONTHLY_BUDGET_USD (0 = no cap)

Prices are configured in settings.AI_PRICES (USD per million tokens) and can be overridden with the
AI_PRICES_JSON environment variable when Anthropic's prices change.
"""
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import AIMessage, AIUsage
from .providers import AIProviderError

MILLION = Decimal(1_000_000)
MICRO = Decimal("0.000001")


def price_for(model: str) -> dict:
    """Longest configured model-id prefix that matches (model ids may carry date suffixes)."""
    prices = settings.AI_PRICES
    matches = [k for k in prices if model and model.startswith(k)]
    return prices[max(matches, key=len)] if matches else {}


def estimate_cost(model: str, *, input_tokens=0, output_tokens=0, cache_read_tokens=0, cache_write_tokens=0) -> Decimal:
    p = price_for(model)
    if not p:
        return Decimal(0)
    total = (Decimal(input_tokens) * Decimal(str(p["input"])) + Decimal(output_tokens) * Decimal(str(p["output"]))
             + Decimal(cache_read_tokens) * Decimal(str(p["cache_read"]))
             + Decimal(cache_write_tokens) * Decimal(str(p["cache_write"]))) / MILLION
    return total.quantize(MICRO)


def tier(user) -> str:
    if user.has_role("premium_student") or user.can_manage_content:
        return "premium"
    if settings.SUBSCRIPTIONS_ENABLED:
        from subscriptions.entitlements import has
        return "premium" if has(user, "ai_plus") else "free"
    return "free"


@dataclass
class QuotaStatus:
    tier: str
    messages_today: int
    message_limit: int
    cost_today: Decimal
    cost_limit: Decimal
    month_cost: Decimal
    month_budget: Decimal

    @property
    def messages_left(self) -> int:
        return max(0, self.message_limit - self.messages_today)

    def as_dict(self, *, include_site=False) -> dict:
        data = {"tier": self.tier, "messages_today": self.messages_today, "message_limit": self.message_limit,
                "messages_left": self.messages_left, "cost_today_usd": str(self.cost_today),
                "cost_limit_usd": str(self.cost_limit)}
        if include_site:
            data.update(month_cost_usd=str(self.month_cost), month_budget_usd=str(self.month_budget))
        return data


def quota_status(user) -> QuotaStatus:
    today = timezone.localdate()
    t = tier(user)
    messages = AIMessage.objects.filter(conversation__user=user, role="user", created_at__date=today).count()
    cost = (AIUsage.objects.filter(user=user, created_at__date=today).aggregate(s=Sum("cost_usd"))["s"]
            or Decimal(0)).quantize(MICRO)
    month_start = today.replace(day=1)
    month = (AIUsage.objects.filter(created_at__date__gte=month_start).aggregate(s=Sum("cost_usd"))["s"]
             or Decimal(0)).quantize(MICRO)
    return QuotaStatus(t, messages, settings.AI_DAILY_MESSAGES[t], cost, Decimal(str(settings.AI_DAILY_COST_USD[t])),
                       month, Decimal(str(settings.AI_MONTHLY_BUDGET_USD)))


def check_quota(user) -> QuotaStatus:
    q = quota_status(user)
    if q.messages_today >= q.message_limit:
        raise AIProviderError(f"আজকের AI বার্তার সীমা ({q.message_limit}টি) শেষ। আগামীকাল আবার চেষ্টা করুন।",
                              status=429, code="ai_daily_limit")
    if q.cost_limit and q.cost_today >= q.cost_limit:
        raise AIProviderError("আজকের AI ব্যবহারের সীমা শেষ। আগামীকাল আবার চেষ্টা করুন।", status=429, code="ai_daily_limit")
    if q.month_budget and q.month_cost >= q.month_budget:
        raise AIProviderError("এই মাসের AI বাজেট শেষ হয়ে গেছে। অ্যাডমিনকে জানান।", status=503, code="ai_budget_exhausted")
    return q


def record(user, conversation, *, provider: str, model: str, status: str, message=None, input_tokens=0,
           output_tokens=0, cache_read_tokens=0, cache_write_tokens=0, latency_ms=0, used_fallback=False,
           error_code="") -> AIUsage:
    return AIUsage.objects.create(
        user=user, conversation=conversation, message=message, provider=str(provider)[:20], model=str(model or "")[:60],
        status=status,
        input_tokens=input_tokens, output_tokens=output_tokens, cache_read_tokens=cache_read_tokens,
        cache_write_tokens=cache_write_tokens, latency_ms=latency_ms, used_fallback=used_fallback,
        error_code=error_code[:40],
        cost_usd=estimate_cost(str(model or ""), input_tokens=input_tokens, output_tokens=output_tokens,
                               cache_read_tokens=cache_read_tokens, cache_write_tokens=cache_write_tokens))


def daily_report(days: int = 30) -> list[dict]:
    since = timezone.localdate() - timezone.timedelta(days=days - 1)
    rows = (AIUsage.objects.filter(created_at__date__gte=since)
            .values("created_at__date")
            .annotate(calls=Count("id"), learners=Count("user", distinct=True),
                      errors=Count("id", filter=~Q(status="ok")),
                      fallbacks=Count("id", filter=Q(used_fallback=True)),
                      input_tokens=Sum("input_tokens"), output_tokens=Sum("output_tokens"),
                      cache_read_tokens=Sum("cache_read_tokens"), cost_usd=Sum("cost_usd"))
            .order_by("created_at__date"))
    return [{"date": r.pop("created_at__date").isoformat(), **{k: (str(v.quantize(MICRO)) if isinstance(v, Decimal) else v)
                                                               for k, v in r.items()}} for r in rows]
