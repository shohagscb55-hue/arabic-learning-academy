import time

from django.conf import settings

from progress.services import record_activity

from . import usage
from .models import AIConversation, AIMessage, AIUsage
from .prompts import build_system_blocks
from .providers import AIProviderError, get_provider

GREETINGS = {
    "free": "যেকোনো প্রশ্ন করুন — আমি বাংলায় বুঝিয়ে দেব।",
    "lesson": "চলুন পাঠটি শুরু করি।",
    "quiz": "চলুন অনুশীলন শুরু করি। প্রথম প্রশ্নটি দিন।",
    "roleplay": "চলুন কথোপকথন শুরু করি। আপনি প্রথম লাইনটি বলুন।",
    "grammar": "যে বাক্যটি ঠিক করতে চান বা যে নিয়মটি বুঝতে চান লিখুন।",
    "pronunciation": "যে শব্দ বা বাক্যটি বলতে চান সেটি দিন, অথবা মাইক্রোফোনে বলুন।",
    "review": "চলুন আপনার ভুল আর জমানো শব্দগুলো ঝালিয়ে নিই।",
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
    usage.check_quota(user)  # raises AIProviderError (429 / 503) before anything is spent

    user_msg = AIMessage.objects.create(conversation=conversation, role="user", content=text, input_mode=input_mode)
    provider = get_provider()
    started = time.monotonic()
    try:
        reply = provider.generate(system_blocks=build_system_blocks(user, conversation), messages=_history(conversation))
    except AIProviderError as exc:
        user_msg.delete()  # keep history alternating so the learner can simply resend
        usage.record(user, conversation, provider=provider.name, model=exc.model or getattr(provider, "model", ""),
                     status=AIUsage.Status.ERROR, error_code=f"{exc.code}:{exc.status}",
                     latency_ms=int((time.monotonic() - started) * 1000))
        raise
    msg = AIMessage.objects.create(conversation=conversation, role="assistant", content=reply.text,
                                   input_tokens=reply.input_tokens, output_tokens=reply.output_tokens)
    usage.record(user, conversation, message=msg, provider=provider.name, model=reply.model,
                 status=AIUsage.Status.REFUSED if reply.refused else AIUsage.Status.OK,
                 input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
                 cache_read_tokens=reply.cache_read_tokens, cache_write_tokens=reply.cache_write_tokens,
                 latency_ms=int((time.monotonic() - started) * 1000), used_fallback=reply.used_fallback)
    if not conversation.title:
        conversation.title = text[:80]
    conversation.provider, conversation.model_name = provider.name, reply.model
    conversation.save()
    category = "speaking" if input_mode == "speech" or conversation.mode in ("roleplay", "pronunciation") else (
        "revision" if conversation.mode in ("quiz", "review") else "grammar")
    record_activity(user, category=category, minutes=1)
    return msg
