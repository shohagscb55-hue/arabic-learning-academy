from django.contrib import admin

from .models import SavedWord, Vocabulary


@admin.register(Vocabulary)
class VocabularyAdmin(admin.ModelAdmin):
    list_display = ["arabic", "pronunciation_bn", "meaning_bn", "register", "topic", "level"]
    list_filter = ["register", "level", "part_of_speech"]
    search_fields = ["arabic", "arabic_plain", "meaning_bn"]


admin.site.register(SavedWord)
