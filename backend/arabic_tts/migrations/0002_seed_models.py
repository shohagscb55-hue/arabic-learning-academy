"""Installed and planned models, and the one real Tiny-Voca voice.

Voice a000: the site owner listened to generated samples on 2026-12-05 and confirmed a male voice that is good
enough to use. A3S and SILMA stay switched off until phase 6 tests them; they have no voices yet.
"""
from django.db import migrations

MODELS = [
    dict(key="tiny_voca", name="Tiny-Voca Arabic", version="tiny-voca-arabic@a0123ed", license="Apache-2.0",
         source_url="https://huggingface.co/oddadmix/tiny-voca-arabic", enabled=True, experimental=False,
         notes="CPU (onnxruntime), 4.5 M parameters, one voice, Modern Standard Arabic only, 24 kHz."),
    dict(key="a3s", name="A3S (experimental)", license="", source_url="", enabled=False, experimental=True,
         notes="Not installed. CPU feasibility to be tested in phase 6."),
    dict(key="silma", name="SILMA TTS (experimental)", license="", source_url="", enabled=False, experimental=True,
         notes="Not installed. Needs a CPU test and consented reference recordings (phase 6)."),
]


def seed(apps, schema_editor):
    Model = apps.get_model("arabic_tts", "TTSModelConfig")
    Voice = apps.get_model("arabic_tts", "TTSVoice")
    rows = {m["key"]: Model.objects.update_or_create(key=m["key"], defaults=m)[0] for m in MODELS}
    Voice.objects.update_or_create(voice_name="tiny-voca-a000", defaults=dict(
        model=rows["tiny_voca"], speaker_id=0, language="ar", dialect="msa", gender="male", gender_verified=True,
        verified=True, enabled=True, display_name_ar="صوت فصيح", display_name_en="MSA voice (male)",
        display_name_bn="শুদ্ধ আরবি কণ্ঠ (পুরুষ)",
        notes="Gender and use approved by the site owner after listening, 2026-12-05. Pronunciation quality "
              "not rated yet."))


def unseed(apps, schema_editor):
    apps.get_model("arabic_tts", "TTSModelConfig").objects.filter(key__in=[m["key"] for m in MODELS]).delete()


class Migration(migrations.Migration):
    dependencies = [("arabic_tts", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
