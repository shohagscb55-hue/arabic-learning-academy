"""Turn each shared lesson's single Markdown explanation into typed blocks.

- `## heading` sections become text blocks (grammar blocks in grammar lessons), with the heading as title.
- Paragraphs that start with a Saudi-usage or "remember" label become tip blocks.
- Then: dialogue(s), vocabulary, phrases, a revision block on the last lesson of longer chapters, exercise(s).
- The explanation field is emptied (it is now an optional introduction). Learner-created reference lessons
  are left untouched: their explanation holds the learner's own notes.

Reversible: the reverse rebuilds the Markdown explanation from the text blocks and deletes all blocks.
"""
import re

from django.db import migrations

TIP_LABELS = ("**সৌদি কথ্যে:**", "**মনে রাখুন:**")
HEADING = re.compile(r"^##\s+(?!#)(.+?)\s*$")


def sections(markdown: str):
    """[(title, body)] split on level-2 headings; text before the first heading has an empty title."""
    out, title, lines = [], "", []
    for line in markdown.splitlines():
        m = HEADING.match(line)
        if m:
            if title or "\n".join(lines).strip():
                out.append((title, "\n".join(lines).strip()))
            title, lines = m.group(1).strip(), []
        else:
            lines.append(line)
    if title or "\n".join(lines).strip():
        out.append((title, "\n".join(lines).strip()))
    return out


def text_and_tips(title: str, body: str, text_kind: str):
    """Split a section into text chunks and tip paragraphs, keeping their order."""
    blocks, chunk, first = [], [], True
    for para in re.split(r"\n\s*\n", body):
        if para.strip().startswith(TIP_LABELS):
            if "\n\n".join(chunk).strip():
                blocks.append((text_kind, title if first else "", "\n\n".join(chunk).strip()))
                first = False
            chunk = []
            blocks.append(("tip", "", para.strip()))
        else:
            chunk.append(para)
    rest = "\n\n".join(chunk).strip()
    if rest or (first and title):
        blocks.append((text_kind, title if first else "", rest or title))
    return blocks


def forwards(apps, schema_editor):
    Lesson = apps.get_model("courses", "Lesson")
    LessonTranslation = apps.get_model("courses", "LessonTranslation")
    LessonBlock = apps.get_model("courses", "LessonBlock")
    LessonBlockTranslation = apps.get_model("courses", "LessonBlockTranslation")

    def add(lesson, order, kind, title="", body="", **refs):
        m2m = {k: refs.pop(k) for k in ("vocabulary", "expressions", "review_lessons") if k in refs}
        block = LessonBlock.objects.create(lesson=lesson, order=order, kind=kind, title_bn=title, body_bn=body, **refs)
        for name, items in m2m.items():
            getattr(block, name).set(items)
        if title or body:
            LessonBlockTranslation.objects.create(block=block, language="bn", title=title, body=body)
        return order + 1

    shared = Lesson.objects.filter(created_by__isnull=True).select_related("chapter")
    for lesson in shared.order_by("chapter_id", "order", "id"):
        if LessonBlock.objects.filter(lesson=lesson).exists():
            continue
        order = 0
        text_kind = "grammar" if lesson.skill == "grammar" else "text"
        for title, body in sections(lesson.explanation_bn or ""):
            for kind, t, b in text_and_tips(title, body, text_kind):
                order = add(lesson, order, kind, t, b)
        for dialogue in lesson.dialogues.order_by("order", "id"):
            order = add(lesson, order, "dialogue", "কথোপকথন", dialogue=dialogue)
        words = list(lesson.vocabulary.order_by("order", "id"))
        if words:
            order = add(lesson, order, "vocabulary", "নতুন শব্দ", vocabulary=words)
        phrases = list(lesson.expressions.order_by("order", "id"))
        if phrases:
            order = add(lesson, order, "expressions", "বাক্য ও অভিব্যক্তি", expressions=phrases)
        siblings = list(shared.filter(chapter=lesson.chapter).order_by("order", "id"))
        if len(siblings) >= 3 and siblings[-1].id == lesson.id:
            order = add(lesson, order, "revision", "রিভিশন: এই অধ্যায়ের শব্দ",
                        "এই অধ্যায়ের আগের পাঠগুলোর শব্দ আবার দেখে নিন। প্রতিটি শব্দ শুনুন, জোরে বলুন, "
                        "তারপর অর্থ মিলিয়ে নিন।", review_lessons=siblings[:-1])
        for exercise in lesson.exercises.order_by("order", "id"):
            if exercise.questions.exists():
                order = add(lesson, order, "exercise", "অনুশীলন", exercise=exercise)
        lesson.explanation_bn = ""
        lesson.save(update_fields=["explanation_bn"])
        LessonTranslation.objects.filter(lesson=lesson).update(explanation="")


def backwards(apps, schema_editor):
    Lesson = apps.get_model("courses", "Lesson")
    LessonTranslation = apps.get_model("courses", "LessonTranslation")
    LessonBlock = apps.get_model("courses", "LessonBlock")
    for lesson in Lesson.objects.filter(created_by__isnull=True):
        parts = []
        for b in LessonBlock.objects.filter(lesson=lesson, kind__in=["text", "grammar", "tip"]).order_by("order", "id"):
            parts.append((f"## {b.title_bn}\n\n" if b.title_bn else "") + b.body_bn)
        if parts:
            lesson.explanation_bn = "\n\n".join(parts)
            lesson.save(update_fields=["explanation_bn"])
            LessonTranslation.objects.filter(lesson=lesson, language="bn").update(explanation=lesson.explanation_bn)
        LessonBlock.objects.filter(lesson=lesson).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("courses", "0007_lesson_toc_entry_alter_lesson_explanation_bn_and_more"),
        ("examinations", "0002_questionreview"),
        ("saudi_arabic", "0003_publish_existing"),
        ("vocabulary", "0002_vocabularytranslation"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
