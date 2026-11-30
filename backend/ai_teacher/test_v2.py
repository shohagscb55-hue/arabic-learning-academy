"""Milestone 8: AI teacher v2 — seven modes, usage ledger, quotas, model fallback."""
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

from django.test import override_settings

from accounts.roles import grant
from ai_teacher.models import AIConversation, AIUsage
from ai_teacher.prompts import MODE_INSTRUCTIONS, build_system_blocks
from ai_teacher.providers import AIProviderError, AnthropicProvider
from ai_teacher.usage import estimate_cost
from core.tests.base import ApiTestCase
from examinations.models import QuestionResponse

LIMITS = dict(AI_MODEL="claude-opus-5-5", AI_FALLBACK_MODEL="claude-sonnet-5-5", AI_SERVER_FALLBACKS=False,
              AI_PROVIDER="mock", AI_MONTHLY_BUDGET_USD=50,
              AI_DAILY_MESSAGES={"free": 30, "premium": 200}, AI_DAILY_COST_USD={"free": 0.5, "premium": 3})


def final_message(model="claude-opus-5-5", stop_reason="end_turn", **usage):
    u = dict(input_tokens=1000, output_tokens=500, cache_read_input_tokens=4000, cache_creation_input_tokens=0)
    u.update(usage)
    return SimpleNamespace(stop_reason=stop_reason, model=model, usage=SimpleNamespace(**u),
                           content=[SimpleNamespace(type="text", text="ঠিক আছে")])


@override_settings(**LIMITS)
class AITeacherV2Tests(ApiTestCase):
    def provider(self, *effects):
        """AnthropicProvider whose successive stream() calls return a message or raise an exception."""
        with mock.patch("anthropic.Anthropic"):
            p = AnthropicProvider()
        p.client = mock.MagicMock()
        streams = []
        for effect in effects:
            cm = mock.MagicMock()
            if isinstance(effect, Exception):
                cm.__enter__.side_effect = effect
            else:
                cm.__enter__.return_value.get_final_message.return_value = effect
            streams.append(cm)
        p.client.beta.messages.stream.side_effect = streams
        return p

    @staticmethod
    def status_error(status):
        import anthropic
        response = mock.MagicMock(status_code=status, headers={})
        cls = anthropic.RateLimitError if status == 429 else anthropic.APIStatusError
        return cls("boom", response=response, body=None)

    def send(self, conv, text="hi", provider=None):
        url = f"/api/v1/ai/conversations/{conv.id}/send/"
        if provider is None:
            return self.client.post(url, {"content": text}, format="json")
        with mock.patch("ai_teacher.services.get_provider", return_value=provider):
            return self.client.post(url, {"content": text}, format="json")

    def test_seven_modes(self):
        self.assertEqual(len(AIConversation.Mode.values), 7)
        self.assertTrue(set(AIConversation.Mode.values) <= set(MODE_INSTRUCTIONS))
        self.login()
        for mode in ("grammar", "pronunciation", "review"):
            r = self.client.post("/api/v1/ai/conversations/", {"mode": mode}, format="json")
            self.assertEqual(r.status_code, 201, mode)

    def test_review_mode_sees_recent_mistakes(self):
        QuestionResponse.objects.create(user=self.user, question=self.typed, response_text="ভুল", is_correct=False)
        conv = AIConversation.objects.create(user=self.user, mode="review")
        memory = build_system_blocks(self.user, conv)[1]["text"]
        self.assertIn("correct: كِتَاب", memory)
        self.assertIn("student wrote: ভুল", memory)

    def test_cost_estimate_and_ledger(self):
        # 1000 in x $4 + 500 out x $20 + 4000 cache reads x $0.20, per million tokens
        self.assertEqual(estimate_cost("claude-opus-5-5", input_tokens=1000, output_tokens=500, cache_read_tokens=4000),
                         Decimal("0.014800"))
        self.assertEqual(estimate_cost("claude-opus-5-5-20261101", input_tokens=10**6), Decimal("4.000000"))
        self.assertEqual(estimate_cost("unknown-model", input_tokens=10**6), Decimal(0))
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        self.assertEqual(self.send(conv, provider=self.provider(final_message())).status_code, 200)
        row = AIUsage.objects.get()
        self.assertEqual((row.status, row.cache_read_tokens, row.cost_usd, row.used_fallback),
                         ("ok", 4000, Decimal("0.014800"), False))
        self.assertEqual(row.message.role, "assistant")

    def test_refusal_is_recorded(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        msg = final_message(stop_reason="refusal", output_tokens=0)
        msg.content = []
        self.assertEqual(self.send(conv, provider=self.provider(msg)).status_code, 200)
        self.assertEqual(AIUsage.objects.get().status, "refused")

    def test_fallback_model_on_overload(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        p = self.provider(self.status_error(529), final_message(model="claude-sonnet-5-5"))
        self.assertEqual(self.send(conv, provider=p).status_code, 200)
        models = [c.kwargs["model"] for c in p.client.beta.messages.stream.call_args_list]
        self.assertEqual(models, ["claude-opus-5-5", "claude-sonnet-5-5"])
        row = AIUsage.objects.get()
        self.assertEqual((row.used_fallback, row.model), (True, "claude-sonnet-5-5"))

    def test_both_models_down(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        r = self.send(conv, "again", provider=self.provider(self.status_error(500), self.status_error(503)))
        self.assertEqual((r.status_code, r.data["error"]["code"], r.data["error"]["retryable"]),
                         (502, "ai_provider_error", True))
        self.assertEqual(AIUsage.objects.get().status, "error")
        self.assertFalse(conv.messages.exists())  # learner can simply resend

    def test_rate_limit_is_not_retried_on_fallback(self):
        p = self.provider(self.status_error(429))
        with self.assertRaises(AIProviderError) as ctx:
            p.generate(system_blocks=[], messages=[{"role": "user", "content": "x"}])
        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(p.client.beta.messages.stream.call_count, 1)

    @override_settings(AI_DAILY_MESSAGES={"free": 1, "premium": 5})
    def test_message_quota_by_tier(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        self.assertEqual(self.send(conv).status_code, 200)
        r = self.send(conv)
        self.assertEqual((r.status_code, r.data["error"]["code"]), (429, "ai_daily_limit"))
        grant(self.user, "premium_student")
        self.assertEqual(self.send(conv).status_code, 200)

    def test_cost_quota_and_monthly_budget(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        AIUsage.objects.create(user=self.user, provider="anthropic", model="claude-opus-5-5", cost_usd=Decimal("0.50"))
        r = self.send(conv)
        self.assertEqual((r.status_code, r.data["error"]["code"]), (429, "ai_daily_limit"))
        grant(self.user, "premium_student")  # premium: $3 a day
        self.assertEqual(self.send(conv).status_code, 200)
        AIUsage.objects.create(user=self.other, provider="anthropic", model="claude-opus-5-5", cost_usd=Decimal("60"))
        r = self.send(conv)  # nobody gets past the site's monthly budget
        self.assertEqual((r.status_code, r.data["error"]["code"]), (503, "ai_budget_exhausted"))

    def test_usage_endpoints(self):
        self.login()
        r = self.client.get("/api/v1/ai/usage/")
        self.assertEqual((r.data["tier"], r.data["message_limit"], r.data["messages_left"]), ("free", 30, 30))
        self.assertNotIn("month_budget_usd", r.data)
        self.assertEqual(self.client.get("/api/v1/admin/ai-usage/").status_code, 403)
        AIUsage.objects.create(user=self.user, provider="anthropic", model="claude-opus-5-5", cost_usd=Decimal("0.25"))
        grant(self.staff, "admin")
        self.login(self.staff)
        report = self.client.get("/api/v1/admin/ai-usage/?days=7").data
        self.assertEqual((report["month_cost_usd"], report["days"][-1]["calls"]), ("0.250000", 1))
