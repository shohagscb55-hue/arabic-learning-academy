from django.contrib import admin

from .models import ArabicExpression


@admin.register(ArabicExpression)
class ArabicExpressionAdmin(admin.ModelAdmin):
    list_display = ["arabic", "meaning_bn", "situation", "register"]
    list_filter = ["situation", "register"]
    search_fields = ["arabic", "meaning_bn"]
