from django.db import migrations
from django.utils import timezone


def forwards(apps, schema_editor):
    Course = apps.get_model("courses", "Course")
    Unit = apps.get_model("courses", "Unit")
    Chapter = apps.get_model("courses", "Chapter")
    Lesson = apps.get_model("courses", "Lesson")
    CourseTranslation = apps.get_model("courses", "CourseTranslation")
    LessonTranslation = apps.get_model("courses", "LessonTranslation")
    now = timezone.now()

    # Before this migration every course was published (verified on the dev database, 4/4).
    for course in Course.objects.all():
        course.status, course.published_at = "published", now
        course.save(update_fields=["status", "published_at"])
        for lang, title, desc in (("bn", course.title_bn, course.description_bn), ("en", course.title_en, "")):
            if title or desc:
                CourseTranslation.objects.update_or_create(course=course, language=lang,
                                                           defaults={"title": title or "", "description": desc or ""})

    # Each old module (now a Unit) gets one chapter with the same name; its lessons move there.
    for unit in Unit.objects.all():
        chapter, _ = Chapter.objects.get_or_create(
            unit=unit, slug=unit.slug,
            defaults={"title_bn": unit.title_bn, "title_ar": unit.title_ar, "title_en": unit.title_en, "order": 1})
        Lesson.objects.filter(module=unit).update(chapter=chapter)

    for lesson in Lesson.objects.all():
        lesson.status = "published" if lesson.is_published else "draft"
        lesson.published_at = now if lesson.is_published else None
        lesson.save(update_fields=["status", "published_at"])
        for lang, title, text in (("bn", lesson.title_bn, lesson.explanation_bn), ("en", lesson.title_en, lesson.explanation_en)):
            if title or text:
                LessonTranslation.objects.update_or_create(lesson=lesson, language=lang,
                                                           defaults={"title": title or "", "explanation": text or ""})


def backwards(apps, schema_editor):
    Lesson = apps.get_model("courses", "Lesson")
    for lesson in Lesson.objects.select_related("chapter"):
        lesson.module_id = lesson.chapter.unit_id if lesson.chapter_id else None
        lesson.is_published = lesson.status == "published"
        lesson.save(update_fields=["module", "is_published"])


class Migration(migrations.Migration):
    dependencies = [("courses", "0004_chapter_coursetranslation_lessontranslation_and_more")]

    operations = [migrations.RunPython(forwards, backwards)]
