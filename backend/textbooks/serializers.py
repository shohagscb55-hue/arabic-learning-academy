from django.core.validators import FileExtensionValidator
from rest_framework import serializers

from .models import Book, BookEdition, BookVolume, LessonPageUpload


class BookVolumeSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = BookVolume
        fields = ["id", "book", "edition", "number", "part", "title_en", "title_bn", "edition_label", "level",
                  "lesson_count"]


class BookEditionSerializer(serializers.ModelSerializer):
    toc_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = BookEdition
        fields = ["id", "book", "name", "publisher", "year", "isbn", "language", "notes", "toc_verified",
                  "toc_verified_at"]
        read_only_fields = ["toc_verified_at"]


class BookSerializer(serializers.ModelSerializer):
    volumes = BookVolumeSerializer(many=True, read_only=True)
    editions = BookEditionSerializer(many=True, read_only=True)

    class Meta:
        model = Book
        fields = [
            "id", "series", "slug", "title_en", "title_ar", "title_bn", "authors", "publisher",
            "description_bn", "copyright_note_bn", "editions", "volumes",
        ]


class LessonPageUploadSerializer(serializers.ModelSerializer):
    image = serializers.FileField(
        write_only=True, validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])])
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = LessonPageUpload
        fields = ["id", "lesson", "image", "file_url", "page_number", "note_bn", "ownership_confirmed", "created_at"]
        read_only_fields = ["created_at"]

    def get_file_url(self, obj) -> str:
        return f"/api/v1/books/page-uploads/{obj.id}/file/"

    def validate_ownership_confirmed(self, value):
        if not value:
            raise serializers.ValidationError("নিশ্চিত করুন যে বইটি আপনি বৈধভাবে কিনেছেন/পেয়েছেন।")
        return value

    def validate_image(self, value):
        if value.size > 8 * 1024 * 1024:
            raise serializers.ValidationError("ফাইল ৮ MB এর বেশি হতে পারবে না।")
        return value
