"""Milestone 3: Unit/Chapter hierarchy, editorial workflow, soft delete, translations, dialogues, editions."""
from core.models import Language, PublishStatus
from core.tests.base import ApiTestCase
from courses.models import Chapter, Course, Lesson, LessonTranslation, Unit
from culture.models import CulturalTopic
from saudi_arabic.models import ArabicExpression, Dialogue, DialogueLine
from textbooks.models import Book, BookEdition, BookVolume
from vocabulary.models import VocabularyTranslation


class HierarchyAndWorkflowTests(ApiTestCase):
    def test_course_detail_nests_units_chapters_lessons(self):
        self.login()
        r = self.client.get(f"/api/curriculum/courses/{self.course.slug}/")
        unit = r.data["units"][0]
        self.assertEqual(unit["chapters"][0]["lessons"][0]["id"], self.lesson.id)
        self.assertEqual(r.data["lesson_count"], 1)

    def test_draft_lessons_and_courses_are_hidden_from_learners(self):
        draft = Lesson.objects.create(chapter=self.chapter, slug="draft", title_bn="খসড়া", explanation_bn="x",
                                      status=PublishStatus.DRAFT)
        self.login()
        self.assertEqual(self.client.get(f"/api/curriculum/lessons/{draft.id}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/curriculum/courses/{self.course.slug}/").data["lesson_count"], 1)
        Course.objects.filter(pk=self.course.pk).update(status=PublishStatus.DRAFT)
        self.assertEqual(self.client.get(f"/api/curriculum/lessons/{self.lesson.id}/").status_code, 404)
        self.assertEqual(self.client.get("/api/curriculum/courses/").data, [])

    def test_soft_delete_hides_but_keeps_rows(self):
        self.lesson.soft_delete()
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())
        self.assertTrue(Lesson.all_objects.filter(pk=self.lesson.pk).exists())
        self.login()
        self.assertEqual(self.client.get(f"/api/curriculum/lessons/{self.lesson.id}/").status_code, 404)
        self.lesson.restore()
        self.assertEqual(self.client.get(f"/api/curriculum/lessons/{self.lesson.id}/").status_code, 200)

    def test_learner_delete_of_own_reference_is_soft(self):
        self.login()
        r = self.client.post("/api/curriculum/lessons/", {"chapter": self.chapter.id, "title_bn": "বই ১",
                                                          "explanation_bn": "নোট", "source_reference": "Book 1"},
                             format="json")
        self.assertEqual(self.client.delete(f"/api/curriculum/lessons/{r.data['id']}/").status_code, 204)
        self.assertTrue(Lesson.all_objects.filter(pk=r.data["id"], deleted_at__isnull=False).exists())

    def test_publishing_sets_published_at_once(self):
        lsn = Lesson.objects.create(chapter=self.chapter, slug="x", title_bn="x", explanation_bn="x")
        self.assertIsNone(lsn.published_at)
        lsn.status = PublishStatus.PUBLISHED
        lsn.save()
        first = lsn.published_at
        self.assertIsNotNone(first)
        lsn.save()
        self.assertEqual(lsn.published_at, first)

    def test_unit_and_chapter_endpoints(self):
        self.login()
        r = self.client.get(f"/api/curriculum/chapters/?unit={self.unit.id}")
        self.assertEqual(r.data[0]["lessons"][0]["id"], self.lesson.id)
        self.assertEqual(self.client.get(f"/api/curriculum/units/?course={self.course.id}").data[0]["chapters"][0]["id"],
                         self.chapter.id)


class TranslationTests(ApiTestCase):
    def test_legacy_columns_are_mirrored(self):
        rows = {t.language: t for t in self.lesson.translations.all()}
        self.assertEqual(rows["bn"].title, "এটা")
        self.assertEqual(rows["en"].title, "This")
        self.lesson.title_bn = "এটা (নতুন)"
        self.lesson.save()
        self.assertEqual(self.lesson.translations.get(language="bn").title, "এটা (নতুন)")
        self.assertEqual(VocabularyTranslation.objects.get(vocabulary=self.word, language="bn").meaning, "বই")

    def test_requested_language_with_fallback_to_bengali(self):
        LessonTranslation.objects.create(lesson=self.lesson, language="ar", title="هَذَا", explanation="شرح")
        self.login()
        url = f"/api/curriculum/lessons/{self.lesson.id}/"
        self.assertEqual(self.client.get(url).data["title"], "এটা")
        self.assertEqual(self.client.get(url, HTTP_ACCEPT_LANGUAGE="ar").data["title"], "هَذَا")
        self.assertEqual(self.client.get(url + "?lang=en").data["title"], "This")
        self.assertEqual(self.client.get(url + "?lang=en").data["explanation"], "ব্যাখ্যা")  # no English text → bn
        self.assertEqual(sorted(self.client.get(url).data["available_languages"]), ["ar", "bn", "en"])

    def test_languages_seeded_with_direction(self):
        self.assertEqual(Language.objects.get(code="ar").direction, "rtl")
        self.assertEqual(Language.objects.get(code="bn").direction, "ltr")


class SaudiCultureTextbookTests(ApiTestCase):
    def test_expression_region_and_draft_visibility(self):
        ArabicExpression.objects.create(situation="greetings", arabic="هلا", pronunciation_bn="হালা", meaning_bn="হ্যালো",
                                        saudi_equivalent="هلا", region="najdi", status=PublishStatus.PUBLISHED)
        ArabicExpression.objects.create(situation="greetings", arabic="مسودة", pronunciation_bn="x", meaning_bn="x",
                                        saudi_equivalent="x")
        self.login()
        r = self.client.get("/api/curriculum/expressions/?region=najdi")
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(r.data["results"][0]["region_label"], "Najdi (Riyadh / central)")
        self.assertEqual(self.client.get("/api/curriculum/expressions/").data["count"], 1)
        self.login(self.staff)
        self.assertEqual(self.client.get("/api/curriculum/expressions/").data["count"], 2)

    def test_dialogues_in_lesson_detail(self):
        d = Dialogue.objects.create(lesson=self.lesson, slug="shop", title_bn="দোকানে", status=PublishStatus.PUBLISHED)
        DialogueLine.objects.create(dialogue=d, order=0, speaker_bn="করিম", arabic="بِكَمْ هَذَا؟", meaning_bn="দাম কত?")
        self.login()
        r = self.client.get(f"/api/curriculum/lessons/{self.lesson.id}/")
        self.assertEqual(r.data["dialogues"][0]["lines"][0]["arabic"], "بِكَمْ هَذَا؟")
        self.assertEqual(self.client.get("/api/curriculum/dialogues/shop/").status_code, 200)

    def test_draft_culture_hidden(self):
        CulturalTopic.objects.create(slug="draft-topic", kind="custom", category="food", title_bn="খসড়া", body_bn="x")
        self.login()
        self.assertEqual(self.client.get("/api/curriculum/culture/draft-topic/").status_code, 404)

    def test_book_edition_verification_flag(self):
        book = Book.objects.create(series="madinah", slug="b", title_en="B", title_ar="ب", title_bn="ব")
        ed = BookEdition.objects.create(book=book, name="Unspecified edition")
        BookVolume.objects.create(book=book, edition=ed, number=1, title_en="Book 1", title_bn="বই ১")
        self.login()
        r = self.client.get("/api/curriculum/books/b/")
        self.assertFalse(r.data["editions"][0]["toc_verified"])
        self.assertEqual(r.data["volumes"][0]["edition"], ed.id)
        self.assertFalse(Chapter.objects.get(pk=self.chapter.pk).textbook_verified)
