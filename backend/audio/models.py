from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models

from core.models import Register, TimeStampedModel


class AudioResource(TimeStampedModel):
    """Recorded pronunciation. When none exists the clients fall back to device/browser TTS."""

    vocabulary = models.ForeignKey("vocabulary.Vocabulary", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="audio")
    expression = models.ForeignKey("saudi_arabic.ArabicExpression", null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="audio")
    lesson = models.ForeignKey("courses.Lesson", null=True, blank=True, on_delete=models.CASCADE, related_name="audio")
    file = models.FileField(
        upload_to="audio/%Y/%m/",
        validators=[FileExtensionValidator(["mp3", "ogg", "wav", "m4a", "webm"])],
    )
    speaker = models.CharField(max_length=120, blank=True)
    dialect = models.CharField(max_length=8, choices=Register.choices, default=Register.FUSHA)
    license_note = models.CharField(max_length=300, help_text="Who recorded it / licence. Required.")

    def clean(self):
        if not any([self.vocabulary_id, self.expression_id, self.lesson_id]):
            raise ValidationError("Audio must belong to a word, an expression or a lesson.")

    def __str__(self):
        return self.file.name
