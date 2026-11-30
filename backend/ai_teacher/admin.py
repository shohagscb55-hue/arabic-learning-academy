from django.contrib import admin

from .models import AIConversation, AIMessage, AIUsage


class MessageInline(admin.TabularInline):
    model = AIMessage
    extra = 0
    readonly_fields = ["role", "content", "input_mode", "input_tokens", "output_tokens", "created_at"]


@admin.register(AIConversation)
class AIConversationAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "mode", "scenario", "updated_at"]
    list_filter = ["mode"]
    inlines = [MessageInline]


@admin.register(AIUsage)
class AIUsageAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "model", "status", "input_tokens", "output_tokens", "cache_read_tokens",
                    "cost_usd", "used_fallback", "latency_ms"]
    list_filter = ["status", "model", "used_fallback"]
    readonly_fields = [f.name for f in AIUsage._meta.fields]

