from types import SimpleNamespace
from unittest import mock

from django.test import override_settings

from ai_teacher.models import AIConversation, AIMessage
from ai_teacher.prompts import TEACHER_RULES, build_system_blocks
from ai_teacher.providers import AIProviderError, AIReply, AnthropicProvider
from ai_teacher.services import _history
from core.tests.base import ApiTestCase
from vocabulary.models import SavedWord


@override_settings(AI_PROVIDER="mock")
class AITeacherTests(ApiTestCase):
    def test_conversation_flow_with_mock_provider(self):
        self.login()
        conv = self.client.post("/api/v1/ai/conversations/", {"mode": "free"}, format="json")
        self.assertEqual(conv.status_code, 201)
        r = self.client.post(f"/api/v1/ai/conversations/{conv.data['id']}/send/", {"content": "সালাম কীভাবে দেব?"},
                             format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["role"], "assistant")
        detail = self.client.get(f"/api/v1/ai/conversations/{conv.data['id']}/").data
        self.assertEqual([m["role"] for m in detail["messages"]], ["user", "assistant"])
        self.assertEqual(detail["title"], "সালাম কীভাবে দেব?")

    def test_conversations_are_private(self):
        conv = AIConversation.objects.create(user=self.other)
        self.login()
        self.assertEqual(self.client.get(f"/api/v1/ai/conversations/{conv.id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/v1/ai/conversations/{conv.id}/send/", {"content": "x"},
                                          format="json").status_code, 404)

    def test_mode_validation(self):
        self.login()
        self.assertEqual(self.client.post("/api/v1/ai/conversations/", {"mode": "roleplay"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/v1/ai/conversations/", {"mode": "lesson"}, format="json").status_code, 400)
        r = self.client.post("/api/v1/ai/conversations/", {"mode": "roleplay", "scenario": "taxi"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_provider_error_returns_bengali_message_and_keeps_history_clean(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        with mock.patch("ai_teacher.services.get_provider") as gp:
            gp.return_value.generate.side_effect = AIProviderError("AI শিক্ষক ব্যস্ত", status=429, retryable=True)
            r = self.client.post(f"/api/v1/ai/conversations/{conv.id}/send/", {"content": "হ্যালো"}, format="json")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.data["error"]["message_bn"], "AI শিক্ষক ব্যস্ত")
        self.assertEqual(r.data["error"]["code"], "ai_provider_error")
        self.assertTrue(r.data["error"]["retryable"])
        self.assertEqual(conv.messages.count(), 0)

    def test_system_prompt_has_cached_rules_and_learner_memory(self):
        SavedWord.objects.create(user=self.user, vocabulary=self.word)
        conv = AIConversation.objects.create(user=self.user, mode="lesson", lesson=self.lesson)
        blocks = build_system_blocks(self.user, conv)
        self.assertEqual(blocks[0]["text"], TEACHER_RULES)
        self.assertIn("cache_control", blocks[0])
        memory = blocks[1]["text"]
        self.assertIn("كِتَاب (বই)", memory)
        self.assertIn("Lesson: এটা", memory)
        self.assertIn("masculine", memory)

    def test_history_alternates_and_marks_speech(self):
        conv = AIConversation.objects.create(user=self.user)
        AIMessage.objects.create(conversation=conv, role="assistant", content="orphan")
        AIMessage.objects.create(conversation=conv, role="user", content="সালাম", input_mode="speech")
        AIMessage.objects.create(conversation=conv, role="user", content="আবার")
        hist = _history(conv)
        self.assertEqual([m["role"] for m in hist], ["user"])
        self.assertIn("Speech-recognition transcript", hist[0]["content"])
        self.assertIn("আবার", hist[0]["content"])

    def test_daily_limit(self):
        self.login()
        conv = AIConversation.objects.create(user=self.user)
        with mock.patch("ai_teacher.services.DAILY_LIMIT", 1):
            self.assertEqual(self.client.post(f"/api/v1/ai/conversations/{conv.id}/send/", {"content": "1"},
                                              format="json").status_code, 200)
            self.assertEqual(self.client.post(f"/api/v1/ai/conversations/{conv.id}/send/", {"content": "2"},
                                              format="json").status_code, 429)

    def test_status_endpoint_never_exposes_key(self):
        self.login()
        with override_settings(AI_PROVIDER="mock"):
            r = self.client.get("/api/v1/ai/status/")
        self.assertEqual(r.data["is_live"], False)
        self.assertNotIn("key", str(r.data).lower())


@override_settings(AI_MODEL="claude-opus-5-5", AI_EFFORT="medium", AI_MAX_TOKENS=16000, AI_SERVER_FALLBACKS=True)
class AnthropicProviderTests(ApiTestCase):
    def _provider(self, final_message):
        with mock.patch("anthropic.Anthropic") as client_cls:
            provider = AnthropicProvider()
        stream_cm = mock.MagicMock()
        stream_cm.__enter__.return_value.get_final_message.return_value = final_message
        provider.client = mock.MagicMock()
        provider.client.beta.messages.stream.return_value = stream_cm
        return provider

    def test_request_shape_and_text_extraction(self):
        msg = SimpleNamespace(stop_reason="end_turn", model="claude-opus-5-5",
                              usage=SimpleNamespace(input_tokens=10, output_tokens=5),
                              content=[SimpleNamespace(type="thinking", thinking=""),
                                       SimpleNamespace(type="text", text="مَرْحَبًا\nউচ্চারণ: মারহাবান")])
        provider = self._provider(msg)
        reply = provider.generate(system_blocks=[{"type": "text", "text": "x"}],
                                  messages=[{"role": "user", "content": "hi"}])
        self.assertIsInstance(reply, AIReply)
        self.assertIn("মারহাবান", reply.text)
        kwargs = provider.client.beta.messages.stream.call_args.kwargs
        self.assertEqual(kwargs["model"], "claude-opus-5-5")
        self.assertEqual(kwargs["thinking"], {"type": "adaptive"})
        self.assertEqual(kwargs["output_config"], {"effort": "medium"})
        self.assertEqual(kwargs["fallbacks"], "default")
        self.assertNotIn("temperature", kwargs)

    def test_refusal_returns_polite_bengali(self):
        msg = SimpleNamespace(stop_reason="refusal", model="claude-opus-5-5",
                              usage=SimpleNamespace(input_tokens=1, output_tokens=0), content=[])
        reply = self._provider(msg).generate(system_blocks=[], messages=[{"role": "user", "content": "x"}])
        self.assertIn("দুঃখিত", reply.text)
