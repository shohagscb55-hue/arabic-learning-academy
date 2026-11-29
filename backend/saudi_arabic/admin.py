from django.contrib import admin

from courses.admin import PublishableAdmin

from .models import ArabicExpression, Dialogue, DialogueLine, ExpressionTranslation


class ExpressionTranslationInline(admin.StackedInline):
    model = ExpressionTranslation
    extra = 0


@admin.register(ArabicExpression)
class ArabicExpressionAdmin(PublishableAdmin):
    list_display = ["arabic", "meaning_bn", "situation", "register", "region", "status", "deleted_at"]
    list_filter = ["status", "situation", "register", "region"]
    search_fields = ["arabic", "meaning_bn"]
    inlines = [ExpressionTranslationInline]


class DialogueLineInline(admin.TabularInline):
    model = DialogueLine
    extra = 1


@admin.register(Dialogue)
class DialogueAdmin(PublishableAdmin):
    list_display = ["title_bn", "lesson", "situation", "register", "region", "status"]
    list_filter = ["status", "register", "region"]
    inlines = [DialogueLineInline]
