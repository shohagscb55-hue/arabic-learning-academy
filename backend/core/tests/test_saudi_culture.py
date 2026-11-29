"""Milestone 7: Saudi dialect (regions, situations, dialogues), content validation, legal review dates."""
import io
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from core.content_validation import (
    check_dialogue, check_expression, check_topic, check_vocabulary, is_official, validate_all,
)
from core.models import AuditLog, PublishStatus
from core.tests.base import ApiTestCase
from courses.content_io import import_all
from culture.models import CulturalTopic
from saudi_arabic.models import ArabicExpression, Dialogue, DialogueLine
from vocabulary.models import Vocabulary

STARTER = Path(settings.BASE_DIR) / "content" / "starter"


def phrase(**kw):
    data = dict(situation="greetings", arabic="كَيْفَك؟", pronunciation_bn="কাইফাক?", meaning_bn="কেমন আছেন?",
                meaning_en="How are you?", register="saudi", saudi_equivalent="كَيْفَك؟",
                fusha_equivalent="كَيْفَ حَالُكَ؟", status=PublishStatus.PUBLISHED)
    data.update(kw)
    return ArabicExpression.objects.create(**data)


def fields(issues, severity="error"):
    return sorted({i.field for i in issues if i.severity == severity})


class StarterContentValidationTests(TestCase):
    """The shipped content must pass every automatic check."""

    @classmethod
    def setUpTestData(cls):
        import_all(STARTER)

    def test_no_errors(self):
        errors = [str(i) for i in validate_all() if i.severity == "error"]
        self.assertEqual(errors, [])

    def test_fourteen_situations_each_with_phrases(self):
        for value, _ in ArabicExpression.Situation.choices:
            n = ArabicExpression.objects.filter(situation=value, status="published", variant_of__isnull=True).count()
            self.assertGreaterEqual(n, 4, value)
        self.assertEqual(len(ArabicExpression.Situation.choices), 14)

    def test_saudi_dialogue_for_every_situation(self):
        situations = set(Dialogue.all_objects.filter(register="saudi").values_list("situation", flat=True))
        self.assertEqual(situations, set(ArabicExpression.Situation.values))
        # Written for the app, waiting for a native speaker's review: not visible to learners yet.
        self.assertFalse(Dialogue.objects.filter(register="saudi", status="published").exists())

    def test_regional_variants(self):
        najdi = ArabicExpression.objects.get(arabic="وِشْ لَوْنَك؟")
        self.assertEqual((najdi.region, najdi.variant_of.arabic), ("najdi", "كَيْفَك؟"))
        hijazi = ArabicExpression.all_objects.filter(region="hijazi")
        self.assertGreaterEqual(hijazi.count(), 4)
        self.assertTrue(all(v.variant_of_id for v in hijazi))

    def test_legal_topics_cite_official_sources(self):
        for t in CulturalTopic.objects.filter(kind="legal"):
            self.assertTrue(is_official(t.source_url), t.source_url)


class ValidationRuleTests(TestCase):
    def test_wrong_scripts_are_caught(self):
        e = phrase(arabic="kaifak", pronunciation_bn="كيفك", meaning_bn="How are you")
        self.assertEqual(fields(check_expression(e)), ["arabic", "meaning_bn", "pronunciation_bn"])

    def test_register_needs_its_forms_and_examples_need_translations(self):
        e = phrase(register="both", fusha_equivalent="", example_arabic="كَيْفَك يَا كَرِيم؟")
        self.assertEqual(fields(check_expression(e)), ["example_bn", "example_pronunciation_bn", "fusha_equivalent"])
        e = phrase(arabic="هلا", register="saudi", saudi_equivalent="")
        self.assertIn("saudi_equivalent", fields(check_expression(e)))

    def test_variant_rules(self):
        base = phrase()
        ok = phrase(arabic="إِيش أَخْبَارَك؟", region="hijazi", variant_of=base)
        self.assertEqual(fields(check_expression(ok)), [])
        general = phrase(arabic="x؟", pronunciation_bn="এক্স", region="general", variant_of=base)
        self.assertIn("region", fields(check_expression(general)))
        other_situation = phrase(arabic="فِين؟", situation="questions", region="hijazi", variant_of=base)
        self.assertIn("variant_of", fields(check_expression(other_situation)))
        chained = phrase(arabic="دَا؟", region="najdi", variant_of=ok)
        self.assertIn("variant_of", fields(check_expression(chained)))
        duplicate_region = phrase(arabic="كِيفك؟", region="hijazi", variant_of=base)
        self.assertIn("region", fields(check_expression(duplicate_region)))

    def test_dialogue_rules(self):
        d = Dialogue.objects.create(slug="d", title_bn="সংলাপ", register="saudi", situation="", status="published")
        DialogueLine.objects.create(dialogue=d, order=0, speaker_bn="করিম", arabic="هلا", pronunciation_bn="halā",
                                    meaning_bn="স্বাগতম")
        self.assertEqual(fields(check_dialogue(d)), ["lines", "pronunciation_bn", "situation"])

    def test_vocabulary_rules(self):
        w = Vocabulary.objects.create(arabic="kitab", pronunciation_bn="কিতাব", meaning_bn="বই")
        self.assertEqual(fields(check_vocabulary(w)), ["arabic"])

    def test_legal_topic_rules(self):
        t = CulturalTopic.objects.create(slug="t", kind="legal", category="laws", title_bn="আইন", body_bn="বিষয়",
                                         source_url="http://example.com", source_name="")
        self.assertEqual(fields(check_topic(t)), ["source_name", "source_url"])
        self.assertIn("source_checked_on", fields(check_topic(t), "warning"))
        custom_law = CulturalTopic.objects.create(slug="c", kind="custom", category="laws", title_bn="আইন", body_bn="বিষয়")
        self.assertEqual(fields(check_topic(custom_law)), ["kind"])
        for url, ok in [("https://www.absher.sa", True), ("https://my.gov.sa/x", True), ("https://moi.gov.sa", True),
                        ("http://my.gov.sa", False), ("https://gov.sa.example.com", False), ("https://evilgov.sa", False)]:
            self.assertEqual(is_official(url), ok, url)

    def test_command_fails_on_errors(self):
        phrase(arabic="kaifak")
        with self.assertRaises(CommandError):
            call_command("validate_content", "--quiet", stdout=io.StringIO())


class LegalReviewTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.topic = CulturalTopic.objects.create(
            slug="legal-iqama", kind="legal", category="laws", title_bn="ইকামা", body_bn="নিয়ম",
            source_name="Absher", source_url="https://www.absher.sa", status=PublishStatus.PUBLISHED)

    def test_status_lifecycle(self):
        today = timezone.localdate()
        self.assertEqual((self.topic.review_status, self.topic.is_verified), ("unverified", False))
        self.topic.source_checked_on = today - timedelta(days=10)
        self.assertEqual((self.topic.review_status, self.topic.review_due_on), ("verified", today + timedelta(days=170)))
        self.topic.source_checked_on = today - timedelta(days=181)
        self.assertEqual((self.topic.review_status, self.topic.is_verified), ("review_due", False))
        custom = CulturalTopic(kind="custom", category="food")
        self.assertEqual((custom.review_status, custom.is_verified), ("not_required", True))

    def test_mark_checked_api(self):
        url = f"/api/v1/culture/topics/{self.topic.slug}/mark-checked/"
        self.login()
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 403)
        self.login(self.staff)
        future = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.assertEqual(self.client.post(url, {"checked_on": future}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"source_url": "http://x.sa"}, format="json").status_code, 400)
        r = self.client.post(url, {}, format="json")
        self.assertEqual((r.status_code, r.data["review_status"]), (200, "verified"))
        self.topic.refresh_from_db()
        self.assertEqual((self.topic.source_checked_on, self.topic.source_checked_by), (timezone.localdate(), self.staff))
        self.assertTrue(AuditLog.objects.filter(action="culture.source_checked").exists())
        public = self.client.get(f"/api/v1/public/culture/topics/{self.topic.slug}/").data
        self.assertEqual((public["review_status"], public["is_verified"]), ("verified", True))

    def test_review_due_command(self):
        out = io.StringIO()
        call_command("culture_review_due", stdout=out)
        self.assertIn("UNVERIFIED  legal-iqama", out.getvalue())
        with self.assertRaises(CommandError):
            call_command("culture_review_due", "--fail", stdout=io.StringIO())
        CulturalTopic.objects.filter(pk=self.topic.pk).update(source_checked_on=timezone.localdate() - timedelta(days=200))
        out = io.StringIO()
        call_command("culture_review_due", stdout=out)
        self.assertIn("OVERDUE", out.getvalue())
        CulturalTopic.objects.filter(pk=self.topic.pk).update(source_checked_on=timezone.localdate() - timedelta(days=170))
        out = io.StringIO()
        call_command("culture_review_due", "--fail", stdout=out)  # due within 14 days: listed, not a failure
        self.assertIn("DUE SOON", out.getvalue())


class VariantApiTests(ApiTestCase):
    def test_variants_listed_on_main_phrase_only_when_published(self):
        base = phrase()
        published = phrase(arabic="وِشْ لَوْنَك؟", pronunciation_bn="ওয়িশ লোনাক?", region="najdi", variant_of=base)
        phrase(arabic="إِيش أَخْبَارَك؟", pronunciation_bn="ঈশ আখবারাক?", region="hijazi", variant_of=base,
               status=PublishStatus.IN_REVIEW)
        self.login()
        r = self.client.get(f"/api/v1/saudi/expressions/?situation=greetings&region=general")
        main = next(e for e in r.data["results"] if e["id"] == base.id)
        self.assertEqual([v["arabic"] for v in main["variants"]], ["وِشْ لَوْنَك؟"])
        public = self.client.get("/api/v1/public/saudi/expressions/").data
        self.assertEqual({e["arabic"] for e in public}, {"كَيْفَك؟", "وِشْ لَوْنَك؟"})
        self.assertEqual(next(e for e in public if e["id"] == published.id)["variant_of"], base.id)

    def test_api_rejects_bad_variant(self):
        base = phrase()
        self.login(self.staff)
        r = self.client.post("/api/v1/saudi/expressions/", {
            "situation": "questions", "arabic": "فِين؟", "pronunciation_bn": "ফীন?", "meaning_bn": "কোথায়?",
            "saudi_equivalent": "فِين؟", "region": "hijazi", "variant_of": base.id}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("variant_of", r.data["error"]["fields"])
