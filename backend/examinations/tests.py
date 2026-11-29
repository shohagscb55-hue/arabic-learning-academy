from datetime import timedelta

from django.utils import timezone

from examinations.grading import grade
from examinations.models import Answer, Exam, ExamAttempt, Question, QuestionResponse
from core.tests.base import ApiTestCase
from progress.models import DailyGoal, LearningProgress


class GradingTests(ApiTestCase):
    def test_choice_correct_and_wrong_with_feedback(self):
        self.assertTrue(grade(self.mcq, answer_id=self.mcq_right.id).is_correct)
        res = grade(self.mcq, answer_id=self.mcq_wrong.id)
        self.assertFalse(res.is_correct)
        self.assertIn("এটা স্ত্রীবাচক", res.feedback_bn)
        self.assertEqual(res.correct_answers, ["هَذَا"])

    def test_choice_with_foreign_answer_id_is_wrong(self):
        other_q = Question.objects.create(kind="mcq", prompt_bn="x", explanation_bn="y")
        foreign = Answer.objects.create(question=other_q, text="z", is_correct=True)
        self.assertFalse(grade(self.mcq, answer_id=foreign.id).is_correct)

    def test_typed_answer_ignores_harakat_but_not_words(self):
        self.assertTrue(grade(self.typed, response_text="كتاب").is_correct)
        self.assertTrue(grade(self.typed, response_text=" كِتَابُ ").is_correct)
        self.assertFalse(grade(self.typed, response_text="").is_correct)
        res = grade(self.typed, response_text="كتب")
        self.assertFalse(res.is_correct)

    def test_near_miss_is_hinted_but_still_wrong(self):
        q = Question.objects.create(kind="bn_to_ar", prompt_bn="স্কুল", explanation_bn="مدرسة")
        Answer.objects.create(question=q, text="مَدْرَسَة", is_correct=True)
        res = grade(q, response_text="مدرسا")
        self.assertFalse(res.is_correct)
        self.assertTrue(res.near_miss)


class PracticeFlowTests(ApiTestCase):
    def test_public_question_never_leaks_correct_answers(self):
        self.login()
        r = self.client.get(f"/api/assessment/exercises/{self.exercise.id}/")
        self.assertEqual(r.status_code, 200)
        qs = {q["id"]: q for q in r.data["questions"]}
        self.assertEqual(qs[self.mcq.id]["answer_mode"], "choice")
        self.assertEqual({o["text"] for o in qs[self.mcq.id]["options"]}, {"هَذَا", "هَذِهِ"})
        self.assertNotIn("is_correct", str(r.data))
        self.assertEqual(qs[self.typed.id]["options"], [])
        self.assertEqual(qs[self.typed.id]["answer_mode"], "text")

    def test_check_records_response_and_daily_goal(self):
        self.login()
        r = self.client.post(f"/api/assessment/questions/{self.mcq.id}/check/", {"answer_id": self.mcq_wrong.id},
                             format="json")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["is_correct"])
        self.assertIn("explanation_bn", r.data)
        self.assertEqual(QuestionResponse.objects.filter(user=self.user, is_correct=False).count(), 1)
        goal = DailyGoal.objects.get(user=self.user)
        self.assertEqual(goal.questions_answered, 1)
        self.assertEqual(goal.questions_correct, 0)
        self.assertEqual(self.user.streak.current, 1)

    def test_finish_marks_lesson_complete_only_at_70_percent(self):
        self.login()
        self.client.post(f"/api/assessment/questions/{self.mcq.id}/check/", {"answer_id": self.mcq_right.id}, format="json")
        r = self.client.post(f"/api/assessment/exercises/{self.exercise.id}/finish/")
        self.assertEqual(r.data["percent"], 50)
        self.assertEqual(LearningProgress.objects.get(user=self.user, lesson=self.lesson).status, "in_progress")
        self.client.post(f"/api/assessment/questions/{self.typed.id}/check/", {"response_text": "كتاب"}, format="json")
        r = self.client.post(f"/api/assessment/exercises/{self.exercise.id}/finish/")
        self.assertEqual(r.data["percent"], 100)
        self.assertTrue(r.data["passed"])
        self.assertEqual(LearningProgress.objects.get(user=self.user, lesson=self.lesson).status, "completed")
        self.assertEqual(DailyGoal.objects.get(user=self.user).lessons_completed, 1)

    def test_cannot_see_questions_of_other_learners_private_lesson(self):
        private = self.lesson.__class__.objects.create(chapter=self.chapter, slug="mine", title_bn="আমার",
                                                       explanation_bn="x", created_by=self.other,
                                                       source_reference="Book 1")
        ex = private.exercises.create(title_bn="p")
        q = Question.objects.create(exercise=ex, kind="mcq", prompt_bn="p", explanation_bn="p")
        self.login()
        self.assertEqual(self.client.post(f"/api/assessment/questions/{q.id}/check/", {}, format="json").status_code, 404)
        self.assertEqual(self.client.get(f"/api/assessment/exercises/{ex.id}/").status_code, 404)


class ExamTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.exam = Exam.objects.create(title_bn="পরীক্ষা", kind="lesson", pass_percent=50)
        self.exam.questions.set([self.mcq, self.typed])

    def test_start_and_submit_exam_grades_server_side(self):
        self.login()
        attempt = self.client.post(f"/api/assessment/exams/{self.exam.id}/start/").data
        r = self.client.post(f"/api/assessment/attempts/{attempt['id']}/submit/", {"answers": [
            {"question": self.mcq.id, "answer_id": self.mcq_right.id},
            {"question": self.typed.id, "response_text": "قلم"},
        ]}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["score"], r.data["max_score"], r.data["percent"]), (1, 2, 50))
        self.assertTrue(r.data["passed"])
        results = {x["question"]: x for x in r.data["results"]}
        self.assertFalse(results[self.typed.id]["is_correct"])
        self.assertEqual(results[self.typed.id]["correct_answers"], ["كِتَاب"])
        # second submit refused
        again = self.client.post(f"/api/assessment/attempts/{attempt['id']}/submit/", {"answers": []}, format="json")
        self.assertEqual(again.status_code, 400)

    def test_cannot_submit_someone_elses_attempt(self):
        attempt = ExamAttempt.objects.create(user=self.other, exam=self.exam, max_score=2)
        self.login()
        r = self.client.post(f"/api/assessment/attempts/{attempt.id}/submit/", {"answers": []}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_weekly_exam_needs_enough_questions_then_is_stable(self):
        self.login()
        self.assertEqual(self.client.post("/api/assessment/exams/weekly/").status_code, 409)
        for i in range(6):
            q = Question.objects.create(exercise=self.exercise, kind="bn_to_ar", prompt_bn=f"q{i}", explanation_bn="e",
                                        order=10 + i)
            Answer.objects.create(question=q, text="نعم", is_correct=True)
        r1 = self.client.post("/api/assessment/exams/weekly/")
        self.assertEqual(r1.status_code, 200)
        r2 = self.client.post("/api/assessment/exams/weekly/")
        self.assertEqual(r1.data["id"], r2.data["id"])
        self.assertGreaterEqual(len(r1.data["questions"]), 5)
        # other learners don't see it
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/assessment/exams/{r1.data['id']}/").status_code, 404)

    def test_weak_topics_detected(self):
        self.login()
        for _ in range(4):
            QuestionResponse.objects.create(user=self.user, question=self.mcq, is_correct=False)
        QuestionResponse.objects.create(user=self.user, question=self.typed, is_correct=True,
                                        )
        r = self.client.get("/api/progress/weak-topics/")
        self.assertEqual(r.data[0]["topic"], "demonstratives")
        self.assertEqual(r.data[0]["accuracy"], 0)
        old = timezone.now() - timedelta(days=60)
        QuestionResponse.objects.filter(user=self.user).update(created_at=old)
        self.assertEqual(self.client.get("/api/progress/weak-topics/").data, [])
