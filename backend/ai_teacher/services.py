import os

from django.conf import settings
from django.utils import timezone

from progress.services import record_activity

from .models import AIConversation, AIMessage
from .prompts import build_system_blocks
from .providers import AIProviderError, get_provider

DAILY_LIMIT = int(os.getenv("AI_DAILY_MESSAGE_LIMIT", "200"))

GREETINGS = {
    "free": "যেকোনো প্রশ্ন করুন — আমি বাংলায় বুঝিয়ে দেব।",
    "lesson": "চলুন পাঠটি শুরু করি।",
    "quiz": "চলুন অনুশীলন শুরু করি। প্রথম প্রশ্নটি দিন।",
    "roleplay": "চলুন কথোপকথন শুরু করি। আপনি প্রথম লাইনটি বলুন।",
}


def _history(conversation) -> list[dict]:
    """Recent turns in API format, starting with a user turn and strictly alternating."""
    msgs = list(conversation.messages.order_by("-created_at", "-id")[: settings.AI_HISTORY_MESSAGES])[::-1]
    out: list[dict] = []
    for m in msgs:
        content = m.content
        if m.role == "user" and m.input_mode == "speech":
            content = f"[Speech-recognition transcript of what the student said aloud]\n{content}"
        if out and out[-1]["role"] == m.role:
            out[-1]["content"] += "\n\n" + content
        else:
            out.append({"role": m.role, "content": content})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def send_message(user, conversation: AIConversation, text: str, input_mode: str = "text") -> AIMessage:
    today_count = AIMessage.objects.filter(conversation__user=user, role="user",
                                           created_at__date=timezone.localdate()).count()
    if today_count >= DAILY_LIMIT:
        raise AIProviderError("আজকের AI বার্তার সীমা শেষ। আগামীকাল আবার চেষ্টা করুন।", status=429)

    user_msg = AIMessage.objects.create(conversation=conversation, role="user", content=text, input_mode=input_mode)
    provider = get_provider()
    try:
        reply = provider.generate(system_blocks=build_system_blocks(user, conversation), messages=_history(conversation))
    except AIProviderError:
        user_msg.delete()  # keep history alternating so the learner can simply resend
        raise
    msg = AIMessage.objects.create(conversation=conversation, role="assistant", content=reply.text,
                                   input_tokens=reply.input_tokens, output_tokens=reply.output_tokens)
    if not conversation.title:
        conversation.title = text[:80]
    conversation.provider, conversation.model_name = provider.name, reply.model
    conversation.save()
    category = "speaking" if input_mode == "speech" or conversation.mode == "roleplay" else (
        "revision" if conversation.mode == "quiz" else "grammar")
    record_activity(user, category=category, minutes=1)
    return msg
