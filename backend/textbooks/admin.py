from django.contrib import admin
from django.utils import timezone

from .models import Book, BookEdition, BookVolume, LessonPageUpload


class VolumeInline(admin.TabularInline):
    model = BookVolume
    extra = 0


class EditionInline(admin.TabularInline):
    model = BookEdition
    extra = 0
    fields = ["name", "publisher", "year", "isbn", "toc_verified_at", "toc_verified_by"]
    readonly_fields = ["toc_verified_at", "toc_verified_by"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title_en", "series", "authors"]
    inlines = [EditionInline, VolumeInline]
    prepopulated_fields = {"slug": ["title_en"]}


@admin.register(BookEdition)
class BookEditionAdmin(admin.ModelAdmin):
    list_display = ["book", "name", "publisher", "year", "toc_verified_at", "toc_verified_by"]
    readonly_fields = ["toc_verified_at", "toc_verified_by"]
    actions = ["mark_toc_verified"]

    @admin.action(description="I checked the table of contents against the physical edition")
    def mark_toc_verified(self, request, queryset):
        queryset.update(toc_verified_at=timezone.now(), toc_verified_by=request.user)


admin.site.register(BookVolume)
admin.site.register(LessonPageUpload)
