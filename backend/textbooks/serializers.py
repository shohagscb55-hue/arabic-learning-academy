from django.core.validators import FileExtensionValidator
from rest_framework import serializers

from .models import Book, BookEdition, BookVolume, LessonPageUpload, TocEntry


class TocEntrySerializer(serializers.ModelSerializer):
    verified = serializers.BooleanField(read_only=True)
    reference = serializers.CharField(read_only=True)

    class Meta:
        model = TocEntry
        fields = ["id", "volume", "number", "title_ar", "title_bn", "page_start", "page_end", "verified", "reference"]

    def validate(self, attrs):
        start = attrs.get("page_start", getattr(self.instance, "page_start", None))
        end = attrs.get("page_end", getattr(self.instance, "page_end", None))
        if start and end and end < start:
            raise serializers.ValidationError({"page_end": "শেষ পৃষ্ঠা শুরুর পৃষ্ঠার আগে হতে পারে না।"})
        if not (attrs.get("title_ar", getattr(self.instance, "title_ar", "")) or "").strip():
            raise serializers.ValidationError({"title_ar": "বইয়ে যেভাবে ছাপা আছে সেভাবে আরবি শিরোনাম লিখুন।"})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["reference"] = instance.reference()
        return data


class BookVolumeSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, default=0)
    toc_count = serializers.IntegerField(read_only=True, default=0)
    toc_verified = serializers.SerializerMethodField()

    class Meta:
        model = BookVolume
        fields = ["id", "book", "edition", "number", "part", "title_en", "title_bn", "edition_label", "level",
                  "lesson_count", "toc_count", "toc_verified"]

    def get_toc_verified(self, obj) -> bool:
        return bool(obj.edition_id and obj.edition.toc_verified_at)


class BookEditionSerializer(serializers.ModelSerializer):
    toc_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = BookEdition
        fields = ["id", "book", "name", "publisher", "year", "isbn", "language", "notes", "toc_verified",
                  "toc_verified_at"]
        read_only_fields = ["toc_verified_at"]


class VerifyTocSerializer(serializers.Serializer):
    verified = serializers.BooleanField(help_text="true = checked against the printed book; false = withdraw")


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
