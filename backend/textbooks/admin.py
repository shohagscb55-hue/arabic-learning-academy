from django.contrib import admin

from .models import TocEntry, Book, BookEdition, BookVolume, LessonPageUpload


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
        from .toc import verify
        for edition in queryset:
            problems = verify(edition, request.user)
            if problems:
                self.message_user(request, f"{edition}: " + " ".join(problems), level="error")
            else:
                self.message_user(request, f"{edition}: verified")


class TocEntryInline(admin.TabularInline):
    model = TocEntry
    extra = 0
    fields = ["number", "title_ar", "title_bn", "page_start", "page_end"]


@admin.register(BookVolume)
class BookVolumeAdmin(admin.ModelAdmin):
    list_display = ["__str__", "edition"]
    inlines = [TocEntryInline]

    def save_formset(self, request, form, formset, change):
        super().save_formset(request, form, formset, change)
        if formset.model is TocEntry and formset.has_changed() and form.instance.edition_id:
            from .toc import unverify
            unverify([form.instance.edition])  # edited TOC must be checked again
admin.site.register(LessonPageUpload)
