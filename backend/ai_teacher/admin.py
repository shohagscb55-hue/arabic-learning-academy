from django.contrib import admin

from .models import AIConversation, AIMessage


class MessageInline(admin.TabularInline):
    model = AIMessage
    extra = 0
    readonly_fields = ["role", "content", "input_mode", "input_tokens", "output_tokens", "created_at"]


@admin.register(AIConversation)
class AIConversationAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "mode", "scenario", "updated_at"]
    list_filter = ["mode"]
    inlines = [MessageInline]
