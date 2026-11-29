"""Load the original starter curriculum. Safe to run repeatedly (updates in place, never deletes
learner history)."""
import random

from django.core.management.base import BaseCommand
from django.db import transaction

from audio.models import AudioResource  # noqa: F401  (kept for admin uploads)
from culture.models import CulturalTopic
from examinations.models import Answer, Exercise, Question
from saudi_arabic.models import ArabicExpression, Dialogue, DialogueLine
from textbooks.models import Book, BookEdition, BookVolume
from vocabulary.models import Vocabulary
from courses.models import Chapter, Course, Lesson, Unit
from courses.seed import bayna_yadayk, culture, foundations, madinah, saudi

SAUDI_GROUPS = [
    ("saudi-basics", "মৌলিক কথাবার্তা", "الأَسَاسِيَّات", ["greetings", "introduction", "questions", "courtesy"]),
    ("saudi-around-town", "বাজার, খাবার ও চলাফেরা", "فِي المَدِينَة", ["shopping", "restaurant", "transport", "directions"]),
    ("saudi-work", "কর্মস্থলে সৌদি আরবি", "فِي العَمَل", ["workplace", "manager", "customer", "colleague", "appointment"]),
    ("saudi-emergency", "জরুরি অবস্থা", "الطَّوَارِئ", ["emergency"]),
]
REPLY_TARGET = {0: "greetings", 1: "greetings", 2: "courtesy", 3: "workplace", 4: "courtesy"}


class Command(BaseCommand):
    help = "Seed original Arabic learning content (idempotent)."

    @transaction.atomic
    def handle(self, *args, **opts):
        self.counts = {"lessons": 0, "vocabulary": 0, "expressions": 0, "questions": 0}
        books = self.seed_books()
        self.seed_foundations()
        self.seed_saudi()
        self.seed_textbook_track("madinah", "madinah-companion", "মদিনা আরবি কোর্স — সহায়ক পাঠ",
                                 "المَدِينَة المُنَوَّرَة", madinah, books["madinah"], order=3,
                                 description="মদিনা বইয়ের ধাঁচে ধাপে ধাপে ব্যাকরণ — নিজের ভাষায় বাংলা ব্যাখ্যা। "
                                             "নিজের বইয়ের পাঠ রেফারেন্সও যোগ করতে পারবেন।")
        self.seed_textbook_track("bayna_yadayk", "bayna-yadayk-companion", "আল-আরাবিয়্যাহ বাইনা ইয়াদাইক — সহায়ক পাঠ",
                                 "العَرَبِيَّة بَيْنَ يَدَيْك", bayna_yadayk, books["bayna_yadayk"], order=4,
                                 description="দৈনন্দিন বিষয়ভিত্তিক কথোপকথন — শোনা, বলা, পড়া ও লেখা।")
        self.seed_culture()
        self.stdout.write(self.style.SUCCESS(f"Seeded: {self.counts}"))

    # ------------------------------------------------------------------ helpers
    def unit_chapter(self, course, slug, defaults):
        """Each seeded section is one Unit with a single Chapter of the same name (textbook-verified
        chapter structures are entered by admins from the physical editions, never invented here)."""
        unit, _ = Unit.objects.update_or_create(course=course, slug=slug, defaults=defaults)
        chapter_defaults = {k: v for k, v in defaults.items() if k in ("title_bn", "title_ar", "title_en", "description_bn")}
        return Chapter.objects.update_or_create(unit=unit, slug=slug, defaults={**chapter_defaults, "order": 1})

    def lesson(self, chapter, order, spec, **extra):
        lesson, _ = Lesson.all_objects.update_or_create(
            chapter=chapter, slug=spec["slug"],
            defaults=dict(title_bn=spec["title_bn"], title_ar=spec.get("title_ar", ""), title_en=spec.get("title_en", ""),
                          skill=spec.get("skill", "vocabulary"), topic=spec.get("topic", ""), order=order,
                          estimated_minutes=spec.get("minutes", 10), explanation_bn=spec["explanation_bn"],
                          created_by=None, status="published", **extra))
        self.counts["lessons"] += 1
        return lesson

    def vocab(self, lesson, order, row, **extra):
        arabic, pron, bn, en, pos, *rest = row
        opts = rest[0] if rest else {}
        obj, _ = Vocabulary.objects.update_or_create(
            lesson=lesson, arabic=arabic,
            defaults=dict(pronunciation_bn=pron, meaning_bn=bn, meaning_en=en, part_of_speech=pos, order=order,
                          topic=lesson.topic, gender=opts.get("gender", ""), **extra))
        self.counts["vocabulary"] += 1
        return obj

    def exercise(self, lesson, title="অনুশীলন", kind="practice"):
        ex, _ = Exercise.objects.update_or_create(
            lesson=lesson, order=0, defaults=dict(title_bn=f"{title}: {lesson.title_bn}", kind=kind,
                                                  instructions_bn="প্রতিটি প্রশ্নের উত্তর দিন। ভুল হলে ব্যাখ্যা পড়ে আবার চেষ্টা করুন।"))
        return ex

    def question(self, exercise, order, *, kind, prompt_bn, explanation_bn, topic="", skill=None, arabic_text="",
                 audio_text="", answers=None, accepted=None, difficulty=1):
        q, _ = Question.objects.update_or_create(
            exercise=exercise, order=order,
            defaults=dict(kind=kind, prompt_bn=prompt_bn, explanation_bn=explanation_bn, topic=topic or exercise.lesson.topic,
                          skill=skill or exercise.lesson.skill, arabic_text=arabic_text, audio_text=audio_text,
                          difficulty=difficulty))
        wanted = [(t, c, f) for t, c, f in answers] if answers else [(a, True, "") for a in accepted or []]
        current = [(a.text, a.is_correct, a.feedback_bn) for a in q.answers.order_by("order", "id")]
        if current != wanted:
            q.answers.all().delete()
            Answer.objects.bulk_create([Answer(question=q, text=t, is_correct=c, feedback_bn=f, order=i)
                                        for i, (t, c, f) in enumerate(wanted)])
        self.counts["questions"] += 1
        return q

    def spec_questions(self, exercise, specs, start=0):
        for i, s in enumerate(specs, start):
            self.question(exercise, i, kind=s["kind"], prompt_bn=s["prompt_bn"], explanation_bn=s["explanation_bn"],
                          topic=s.get("topic", ""), skill=s.get("skill"), arabic_text=s.get("arabic_text", ""),
                          audio_text=s.get("audio_text", ""), answers=s.get("answers"), accepted=s.get("accepted"))
        return start + len(specs)

    def vocab_questions(self, exercise, words, pool, start):
        """Meaning MCQ, listening MCQ and Bengali→Arabic typing questions from lesson vocabulary."""
        rnd = random.Random(exercise.lesson.slug)
        words = [w for w in words if w.part_of_speech != "letter"]
        i = start
        others = [w for w in pool if w.meaning_bn not in {x.meaning_bn for x in words}]
        for w in words[:4]:
            distract = [x.meaning_bn for x in words if x.id != w.id and x.meaning_bn != w.meaning_bn]
            distract = list(dict.fromkeys(distract)) or []
            if len(distract) < 3:
                distract += [x.meaning_bn for x in rnd.sample(others, min(3, len(others)))]
            opts = [(w.meaning_bn, True, "")] + [(d, False, f"এটা অন্য শব্দের অর্থ।") for d in
                                                 list(dict.fromkeys(distract))[:3] if d != w.meaning_bn]
            self.question(exercise, i, kind="ar_to_bn", prompt_bn="এই শব্দের অর্থ কী?", arabic_text=w.arabic,
                          audio_text=w.arabic, skill="vocabulary", answers=opts,
                          explanation_bn=f"{w.arabic} ({w.pronunciation_bn}) মানে “{w.meaning_bn}”।")
            i += 1
        for w in words[:2]:
            choices = [x for x in words if x.id != w.id and x.arabic_plain != w.arabic_plain][:3]
            if len(choices) < 2:
                continue
            self.question(exercise, i, kind="listening", prompt_bn="🔊 শুনুন: কোন শব্দটি বলা হলো?", audio_text=w.arabic,
                          skill="listening", explanation_bn=f"বলা হয়েছে: {w.arabic} ({w.pronunciation_bn}) — {w.meaning_bn}।",
                          answers=[(w.arabic, True, "")] + [(c.arabic, False, f"এটা {c.pronunciation_bn} — {c.meaning_bn}।")
                                                            for c in choices])
            i += 1
        typed = [w for w in words if w.part_of_speech in ("noun", "adjective") and " " not in w.arabic and "..." not in w.arabic]
        for w in typed[:2]:
            self.question(exercise, i, kind="bn_to_ar", prompt_bn=f"আরবিতে লিখুন: “{w.meaning_bn}”", skill="writing",
                          explanation_bn=f"“{w.meaning_bn}” = {w.arabic} ({w.pronunciation_bn})। হরকত ছাড়া লিখলেও চলবে।",
                          accepted=[w.arabic], difficulty=2)
            i += 1
        return i

    # ------------------------------------------------------------------ sections
    def seed_books(self):
        out = {}
        for b in culture.BOOKS:
            book, _ = Book.objects.update_or_create(
                slug=b["slug"], defaults=dict(series=b["series"], title_en=b["title_en"], title_ar=b["title_ar"],
                                              title_bn=b["title_bn"], authors=b["authors"], publisher=b["publisher"],
                                              description_bn=b["description_bn"], copyright_note_bn=culture.COPYRIGHT_NOTE_BN))
            edition, _ = BookEdition.objects.get_or_create(
                book=book, name="Unspecified edition",
                defaults={"notes": "Placeholder until an admin records the actual edition and verifies its "
                                   "table of contents against the printed book."})
            for number, en, bn, level in b["volumes"]:
                BookVolume.objects.update_or_create(book=book, number=number, part=None,
                                                    defaults=dict(title_en=en, title_bn=bn, level=level, edition=edition))
            out[b["series"]] = book
        return out

    def seed_foundations(self):
        course, _ = Course.objects.update_or_create(
            slug="foundations", defaults=dict(track="foundations", title_bn="ভিত্তি: বর্ণমালা ও উচ্চারণ",
                                              title_ar="الأَسَاس: الحُرُوف وَالنُّطْق", title_en="Foundations",
                                              description_bn="একদম শূন্য থেকে শুরু — আরবি অক্ষর, হরকত, সঠিক উচ্চারণ, সংখ্যা ও দিন।",
                                              level="beginner", order=1, status="published"))
        m1, _ = self.unit_chapter(course=course, slug="alphabet", defaults=dict(
            title_bn="আরবি বর্ণমালা", title_ar="الحُرُوف الهِجَائِيَّة", order=1,
            description_bn="২৮টি অক্ষর — নাম, আওয়াজ ও উদাহরণ শব্দ।"))
        names = [l[2] for l in foundations.LETTERS]
        for idx, (slug, title, letters_str, a, b) in enumerate(foundations.ALPHABET_GROUPS):
            group = foundations.LETTERS[a:b]
            body = foundations.ALPHABET_INTRO + "\n".join(
                f"\n### {name_bn} — আওয়াজ: {sound}\n\n{letter}\n\n{hint}\n\nউদাহরণ:\n\n{ex_ar}\n\nউচ্চারণ: {ex_pron} — অর্থ: {ex_bn}\n"
                for letter, name_ar, name_bn, sound, hint, ex_ar, ex_pron, ex_bn in group)
            lesson = self.lesson(m1, idx + 1, {"slug": slug, "title_bn": title, "title_ar": letters_str,
                                               "title_en": f"Alphabet {idx + 1}", "skill": "alphabet",
                                               "topic": "alphabet", "explanation_bn": body})
            words = []
            for j, (letter, name_ar, name_bn, sound, hint, ex_ar, ex_pron, ex_bn) in enumerate(group):
                self.vocab(lesson, j * 2, (letter, name_bn, f"অক্ষর {name_bn} (আওয়াজ: {sound})", name_ar, "letter"),
                           example_arabic=ex_ar, example_bn=f"{ex_pron} — {ex_bn}")
                words.append(self.vocab(lesson, j * 2 + 1, (ex_ar, ex_pron, ex_bn, "", "noun")))
            ex = self.exercise(lesson)
            i = 0
            rnd = random.Random(slug)
            for letter, name_ar, name_bn, sound, *_ in group:
                wrong = rnd.sample([n for n in names if n != name_bn], 3)
                self.question(ex, i, kind="mcq", prompt_bn="এই অক্ষরের নাম কী?", arabic_text=letter, topic="alphabet",
                              skill="alphabet", explanation_bn=f"{letter} অক্ষরের নাম “{name_bn}”, আওয়াজ “{sound}”।",
                              answers=[(name_bn, True, "")] + [(w, False, "") for w in wrong])
                i += 1
            for letter, name_ar, name_bn, sound, *_ in group[:2]:
                others = [l[0] for l in group if l[0] != letter][:3]
                self.question(ex, i, kind="listening", prompt_bn="🔊 শুনুন: কোন অক্ষরের নাম বলা হলো?", audio_text=name_ar,
                              topic="alphabet", skill="listening", explanation_bn=f"বলা হয়েছে “{name_bn}” — অক্ষর {letter}।",
                              answers=[(letter, True, "")] + [(o, False, "") for o in others])
                i += 1
            self.vocab_questions(ex, words, [], i)

        m2, _ = self.unit_chapter(course=course, slug="pronunciation", defaults=dict(
            title_bn="হরকত ও উচ্চারণ", title_ar="الحَرَكَات وَالنُّطْق", order=2,
            description_bn="যবর, যের, পেশ, সুকূন, শাদ্দা, তানভীন, লম্বা স্বর এবং কঠিন আওয়াজ।"))
        pool = list(Vocabulary.objects.exclude(part_of_speech="letter")[:60])
        for idx, spec in enumerate(foundations.HARAKAT_LESSONS):
            lesson = self.lesson(m2, idx + 1, spec)
            words = [self.vocab(lesson, j, row) for j, row in enumerate(spec["vocab"])]
            ex = self.exercise(lesson)
            n = self.spec_questions(ex, spec["questions"])
            self.vocab_questions(ex, words, pool, n)

        m3, _ = self.unit_chapter(course=course, slug="numbers-days", defaults=dict(
            title_bn="সংখ্যা ও দিন", title_ar="الأَعْدَاد وَالأَيَّام", order=3,
            description_bn="১ থেকে ১০ এবং সপ্তাহের দিন — কাজ ও কেনাকাটায় সবসময় লাগে।"))
        for idx, (slug, title, title_ar, rows, topic) in enumerate([
            ("numbers-1-10", "সংখ্যা ১–১০", "الأَعْدَاد", foundations.NUMBERS, "numbers"),
            ("days-of-week", "সপ্তাহের দিন", "أَيَّام الأُسْبُوع", foundations.DAYS, "days"),
        ]):
            body = f"## {title}\n\n" + "\n".join(f"{ar}\n\nউচ্চারণ: {pr} — অর্থ: {bn}\n" for ar, pr, bn, en in rows)
            if topic == "days":
                body += "\n**মনে রাখুন:** সৌদি আরবে সাপ্তাহিক ছুটি সাধারণত শুক্রবার ও শনিবার।"
            else:
                body += "\n**সৌদি কথ্যে:** اِثْنَان কে বলা হয় اِثْنَين (ইছনাইন), ثَلَاثَة কে ثَلَاث (ছালাছ)।"
            lesson = self.lesson(m3, idx + 1, {"slug": slug, "title_bn": title, "title_ar": title_ar,
                                               "skill": "vocabulary", "topic": topic, "explanation_bn": body})
            words = [self.vocab(lesson, j, (ar, pr, bn, en, "number" if topic == "numbers" else "noun"))
                     for j, (ar, pr, bn, en) in enumerate(rows)]
            for w in words:  # numbers/days are fine as typed answers
                w.part_of_speech = "noun"
            self.vocab_questions(self.exercise(lesson), words, pool, 0)

    def seed_saudi(self):
        course, _ = Course.objects.update_or_create(
            slug="saudi-spoken", defaults=dict(track="saudi", title_bn="সৌদি কথ্য আরবি", title_ar="اللَّهْجَة السُّعُودِيَّة",
                                               title_en="Saudi Spoken Arabic",
                                               description_bn="সৌদিতে প্রতিদিন যা শুনবেন ও বলবেন — দোকান, ট্যাক্সি, কাজ, জরুরি অবস্থা। "
                                                              "প্রতিটি বাক্যে ফুসহা ও সৌদি রূপ পাশাপাশি।",
                                               level="beginner", order=2, status="published"))
        titles = {s: (bn, ar) for s, bn, ar in saudi.SITUATIONS}
        by_situation = {}
        for row in saudi.EXPRESSIONS:
            by_situation.setdefault(row[0], []).append(row)
        lessons = {}
        for m_idx, (mslug, mtitle, mtitle_ar, situations) in enumerate(SAUDI_GROUPS):
            module, _ = self.unit_chapter(course=course, slug=mslug, defaults=dict(
                title_bn=mtitle, title_ar=mtitle_ar, order=m_idx + 1))
            for l_idx, sit in enumerate(situations):
                bn, ar = titles[sit]
                body = (saudi.INTRO_BN if (m_idx, l_idx) == (0, 0) else f"## {bn}\n\nনিচের বাক্যগুলো শুনুন, জোরে বলুন এবং "
                        "উদাহরণগুলো মুখস্থ করুন। 🟢 সৌদি কথ্য এবং 🔵 ফুসহা দুটোই দেখানো আছে।")
                lesson = self.lesson(module, l_idx + 1, {"slug": f"saudi-{sit}", "title_bn": bn, "title_ar": ar,
                                                         "skill": "conversation", "topic": sit, "explanation_bn": body})
                lessons[sit] = lesson
                exprs = []
                for order, r in enumerate(by_situation.get(sit, [])):
                    (s, reg, arabic, pron, mbn, men, ex_ar, ex_pron, ex_bn, fusha, saudi_eq, note) = r
                    e, _ = ArabicExpression.all_objects.update_or_create(
                        situation=s, arabic=arabic,
                        defaults=dict(status="published", lesson=lesson, register=reg, pronunciation_bn=pron, meaning_bn=mbn, meaning_en=men,
                                      example_arabic=ex_ar, example_pronunciation_bn=ex_pron, example_bn=ex_bn,
                                      fusha_equivalent=fusha, saudi_equivalent=saudi_eq, usage_note_bn=note, order=order))
                    exprs.append(e)
                    self.counts["expressions"] += 1
                ex = self.exercise(lesson)
                rnd = random.Random(sit)
                i = 0
                for e in exprs[:5]:
                    wrong = [x.meaning_bn for x in exprs if x.id != e.id]
                    rnd.shuffle(wrong)
                    self.question(ex, i, kind="ar_to_bn", prompt_bn="এই বাক্যের অর্থ কী?", arabic_text=e.arabic,
                                  audio_text=e.arabic, topic=sit, skill="conversation",
                                  explanation_bn=f"{e.arabic} ({e.pronunciation_bn}) = “{e.meaning_bn}”। {e.usage_note_bn}",
                                  answers=[(e.meaning_bn, True, "")] + [(w, False, "") for w in wrong[:3]])
                    i += 1
                for e in [x for x in exprs if x.register == "saudi" and x.fusha_equivalent][:2]:
                    wrong = [x.arabic for x in exprs if x.id != e.id][:2]
                    if len(wrong) < 2:
                        continue
                    self.question(ex, i, kind="mcq", prompt_bn="ফুসহায় বলা হয় নিচের বাক্যটি। সৌদিরা কথ্য ভাষায় কীভাবে বলে?",
                                  arabic_text=e.fusha_equivalent, topic=sit, skill="conversation",
                                  explanation_bn=f"🔵 ফুসহা: {e.fusha_equivalent}\n🟢 সৌদি: {e.arabic} ({e.pronunciation_bn})",
                                  answers=[(e.arabic, True, "")] + [(w, False, "অর্থ আলাদা।") for w in wrong])
                    i += 1
                if len(exprs) >= 3:
                    e = exprs[0]
                    self.question(ex, i, kind="listening", prompt_bn="🔊 শুনুন: কোন বাক্যটি বলা হলো?", audio_text=e.arabic,
                                  topic=sit, skill="listening", explanation_bn=f"বলা হয়েছে: {e.arabic} — {e.meaning_bn}।",
                                  answers=[(e.arabic, True, "")] + [(x.arabic, False, x.meaning_bn) for x in exprs[1:3]])
                    i += 1
        for idx, (prompt_ar, correct, wrong, expl) in enumerate(saudi.REPLY_PAIRS):
            lesson = lessons[REPLY_TARGET[idx]]
            ex = self.exercise(lesson)
            order = 100 + idx
            self.question(ex, order, kind="conversation", prompt_bn="কেউ আপনাকে বলল এটি। আপনি কী উত্তর দেবেন?",
                          arabic_text=prompt_ar, audio_text=prompt_ar, topic=lesson.topic, skill="conversation",
                          explanation_bn=expl, answers=[(correct, True, "")] + list((t, False, f) for t, f in wrong))

    def seed_textbook_track(self, track, slug, title_bn, title_ar, data, book, *, order, description):
        course, _ = Course.objects.update_or_create(
            slug=slug, defaults=dict(track=track, book=book, title_bn=title_bn, title_ar=title_ar,
                                     title_en=book.title_en, description_bn=description, level="beginner", order=order, status="published"))
        pool = list(Vocabulary.objects.exclude(part_of_speech="letter")[:80])
        lesson_specs = []
        for m_idx, m in enumerate(data.MODULES):
            module, _ = self.unit_chapter(course=course, slug=m["slug"], defaults=dict(
                title_bn=m["title_bn"], title_ar=m.get("title_ar", ""), description_bn=m.get("description_bn", ""),
                order=m_idx + 1))
            for l_idx, spec in enumerate(m["lessons"]):
                lesson = self.lesson(module, l_idx + 1, spec)
                lesson_specs.append((lesson, spec))
                words = [self.vocab(lesson, j, row) for j, row in enumerate(spec.get("vocab", []))]
                ex = self.exercise(lesson)
                n = self.spec_questions(ex, spec.get("questions", []))
                self.vocab_questions(ex, words, pool, n)
        self.unit_chapter(course=course, slug=data.MY_BOOK_MODULE["slug"], defaults=dict(
            title_bn=data.MY_BOOK_MODULE["title_bn"], title_ar=data.MY_BOOK_MODULE["title_ar"],
            description_bn=data.MY_BOOK_MODULE["description_bn"], order=99))
        dialogues = getattr(data, "DIALOGUES", None)
        if dialogues:
            if len(dialogues) != len(lesson_specs):
                raise RuntimeError(f"{len(dialogues)} dialogues for {len(lesson_specs)} lessons — seed data out of sync")
            for (lesson, spec), lines in zip(lesson_specs, dialogues):
                dlg, _ = Dialogue.all_objects.update_or_create(
                    slug=f"{slug}-{spec['slug']}", defaults=dict(
                        lesson=lesson, title_bn=spec["title_bn"], title_ar=spec.get("title_ar", ""),
                        situation="", register="fusha", status="published", order=1))
                DialogueLine.objects.filter(dialogue=dlg).delete()
                DialogueLine.objects.bulk_create([
                    DialogueLine(dialogue=dlg, order=i, speaker_bn=sp, arabic=ar, pronunciation_bn=pr, meaning_bn=bn)
                    for i, (sp, ar, pr, bn) in enumerate(lines)])
                self.counts["dialogues"] = self.counts.get("dialogues", 0) + 1

    def seed_culture(self):
        for idx, (slug, kind, cat, title_bn, title_ar, body, phrases, src_name, src_url) in enumerate(culture.TOPICS):
            topic, _ = CulturalTopic.all_objects.update_or_create(
                slug=slug, defaults=dict(kind=kind, category=cat, title_bn=title_bn, title_ar=title_ar, body_bn=body,
                                         source_name=src_name, source_url=src_url, order=idx,
                                         status="published"))
            if phrases:
                topic.key_phrases.set(ArabicExpression.objects.filter(arabic__in=phrases))
