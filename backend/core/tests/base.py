from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase

from examinations.models import Answer, Exercise, Question
from core.models import PublishStatus
from courses.models import Chapter, Course, Lesson, Unit
from vocabulary.models import Vocabulary

User = get_user_model()


class ApiTestCase(APITestCase):
    """Small fixture: one course / unit / chapter / lesson with a choice and a typed question."""

    def setUp(self):
        cache.clear()  # throttle counters live in the cache
        self.user = User.objects.create_user("karim", "karim@example.com", "Str0ng-pass-123")
        self.other = User.objects.create_user("rahim", "rahim@example.com", "Str0ng-pass-123")
        self.staff = User.objects.create_user("admin", "admin@example.com", "Str0ng-pass-123", is_staff=True)
        self.course = Course.objects.create(track="madinah", slug="madinah-companion", title_bn="মদিনা", order=1,
                                            status=PublishStatus.PUBLISHED)
        self.unit = Unit.objects.create(course=self.course, slug="m1", title_bn="ইউনিট ১", order=1)
        self.chapter = Chapter.objects.create(unit=self.unit, slug="c1", title_bn="অধ্যায় ১", order=1)
        self.lesson = Lesson.objects.create(chapter=self.chapter, status=PublishStatus.PUBLISHED, slug="hadha", title_bn="এটা", title_en="This",
                                            explanation_bn="ব্যাখ্যা", order=1, topic="demonstratives")
        self.word = Vocabulary.objects.create(lesson=self.lesson, arabic="كِتَاب", pronunciation_bn="কিতাব",
                                              meaning_bn="বই")
        self.exercise = Exercise.objects.create(lesson=self.lesson, title_bn="অনুশীলন")
        self.mcq = Question.objects.create(exercise=self.exercise, kind="mcq", prompt_bn="'এটা' (পুং)?",
                                           explanation_bn="هَذَا পুরুষবাচক", topic="demonstratives", order=0)
        self.mcq_right = Answer.objects.create(question=self.mcq, text="هَذَا", is_correct=True)
        self.mcq_wrong = Answer.objects.create(question=self.mcq, text="هَذِهِ", is_correct=False,
                                               feedback_bn="এটা স্ত্রীবাচক")
        self.typed = Question.objects.create(exercise=self.exercise, kind="bn_to_ar", prompt_bn="বই",
                                             explanation_bn="বই = كتاب", topic="vocab", order=1)
        Answer.objects.create(question=self.typed, text="كِتَاب", is_correct=True)

    def login(self, user=None):
        self.client.force_authenticate(user or self.user)
