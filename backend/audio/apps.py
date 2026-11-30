from django.apps import AppConfig


class AudioConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "audio"

    def ready(self):
        from django.db.models.signals import post_save

        from saudi_arabic.models import ArabicExpression
        from vocabulary.models import Vocabulary

        from .jobs import auto_enqueue
        post_save.connect(auto_enqueue, sender=Vocabulary, dispatch_uid="tts-enqueue-vocabulary")
        post_save.connect(auto_enqueue, sender=ArabicExpression, dispatch_uid="tts-enqueue-expression")
