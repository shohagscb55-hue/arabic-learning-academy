from django.contrib import admin

from .models import Book, BookVolume, LessonPageUpload


class VolumeInline(admin.TabularInline):
    model = BookVolume
    extra = 0


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title_en", "series", "authors"]
    inlines = [VolumeInline]
    prepopulated_fields = {"slug": ["title_en"]}


admin.site.register(BookVolume)
admin.site.register(LessonPageUpload)
