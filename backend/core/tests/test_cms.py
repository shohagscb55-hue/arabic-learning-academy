"""Milestone 10: roles (RBAC) and the editorial workflow (draft -> review -> publish), API and Django admin."""
from django.contrib.auth import get_user_model
from django.conf import settings
from django.test import TestCase, override_settings

from accounts.permissions_backend import RolePermissionBackend
from accounts.roles import grant
from core.models import AuditLog, PublishStatus
from core.tests.base import ApiTestCase
from courses.models import Lesson, LessonBlock
from saudi_arabic.models import ArabicExpression, Dialogue, DialogueLine

User = get_user_model()


def user_with(username, *roles):
    u = User.objects.create_user(username, f"{username}@example.com", "Str0ng-pass-123")
    for r in roles:
        grant(u, r)
    return User.objects.get(pk=u.pk)  # fresh role cache


class RoleMatrixTests(TestCase):
    def test_flags_and_admin_permissions_follow_roles(self):
        backend = RolePermissionBackend()
        teacher = user_with("t", "teacher")
        manager = user_with("m", "content_manager")
        admin = user_with("a", "admin")
        student = user_with("s", "student")
        self.assertEqual([(u.is_staff, u.can_author, u.can_publish) for u in (teacher, manager, admin, student)],
                         [(True, True, False), (True, True, True), (True, True, True), (False, False, False)])
        # teacher: edit drafts, no delete; content manager: all content; nobody but admins sees users / private uploads
        self.assertTrue(backend.has_perm(teacher, "courses.change_lesson"))
        self.assertFalse(backend.has_perm(teacher, "courses.delete_lesson"))
        self.assertTrue(backend.has_perm(manager, "courses.delete_lesson"))
        self.assertFalse(backend.has_perm(manager, "accounts.change_user"))
        self.assertFalse(backend.has_perm(manager, "textbooks.view_lessonpageupload"))
        self.assertTrue(backend.has_perm(admin, "accounts.change_user"))
        self.assertTrue(backend.has_perm(admin, "core.view_auditlog"))
        self.assertFalse(backend.has_perm(admin, "core.change_auditlog"))
        self.assertFalse(backend.has_perm(student, "courses.view_lesson"))
        self.assertTrue(backend.has_module_perms(teacher, "courses"))
        self.assertFalse(backend.has_module_perms(teacher, "accounts"))
        # Removing the role removes access.
        from accounts.roles import revoke
        revoke(teacher, "teacher")
        teacher = User.objects.get(pk=teacher.pk)
        self.assertFalse(teacher.is_staff)


class WorkflowApiTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.teacher = user_with("teacher1", "teacher")
        self.manager = user_with("manager1", "content_manager")
        self.draft = Lesson.objects.create(chapter=self.chapter, slug="new", title_bn="নতুন পাঠ", order=9,
                                           status=PublishStatus.DRAFT)

    def act(self, user, action, kind="lesson", pk=None, note=""):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/v1/cms/content/{kind}/{pk or self.draft.pk}/transition/",
                                {"action": action, "note": note}, format="json")

    def test_full_review_cycle(self):
        # Teacher submits; cannot publish.
        self.assertEqual(self.act(self.teacher, "approve").status_code, 403)
        r = self.act(self.teacher, "submit")
        self.assertEqual((r.status_code, r.data["status"]), (200, "in_review"))
        self.assertEqual(self.act(self.teacher, "submit").status_code, 409)  # already in review
        # Manager sees it in the queue, rejects without a note -> 400, with a note -> back to draft.
        self.client.force_authenticate(self.manager)
        queue = self.client.get("/api/v1/cms/content/?status=in_review").data["results"]
        self.assertEqual([(i["type"], i["id"]) for i in queue], [("lesson", self.draft.pk)])
        self.assertIn("approve", queue[0]["allowed_actions"])
        self.assertEqual(self.act(self.manager, "reject").data["error"]["code"], "note_required")
        r = self.act(self.manager, "reject", note="উদাহরণ যোগ করুন")
        self.assertEqual(r.data["status"], "draft")
        self.assertEqual(r.data["last_action"]["note"], "উদাহরণ যোগ করুন")
        # Teacher fixes and resubmits; manager approves; learners now see it.
        self.act(self.teacher, "submit")
        self.assertEqual(self.act(self.manager, "approve").data["status"], "published")
        self.login()
        self.assertEqual(self.client.get(f"/api/v1/lessons/{self.draft.pk}/").status_code, 200)
        # History from the audit log.
        self.client.force_authenticate(self.teacher)
        history = self.client.get(f"/api/v1/cms/content/lesson/{self.draft.pk}/history/").data
        self.assertEqual([h["action"] for h in history], ["submit", "reject", "submit", "approve"])
        self.assertEqual(AuditLog.objects.filter(action="content.approve", actor=self.manager).count(), 1)

    def test_learners_and_students_have_no_cms(self):
        self.login()
        self.assertEqual(self.client.get("/api/v1/cms/dashboard/").status_code, 403)
        self.assertEqual(self.act(self.user, "submit").status_code, 403)

    def test_teacher_can_edit_drafts_not_published_content(self):
        self.client.force_authenticate(self.teacher)
        url = "/api/v1/lesson-blocks/"
        ok = self.client.post(url, {"lesson": self.draft.pk, "kind": "tip", "body_bn": "টিপ"}, format="json")
        self.assertEqual(ok.status_code, 201)
        live = self.client.post(url, {"lesson": self.lesson.pk, "kind": "tip", "body_bn": "টিপ"}, format="json")
        self.assertEqual(live.status_code, 403)
        block = LessonBlock.objects.create(lesson=self.lesson, kind="tip", body_bn="পুরনো")
        self.assertEqual(self.client.patch(f"{url}{block.pk}/", {"body_bn": "নতুন"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"{url}{ok.data['id']}/").status_code, 403)  # deleting: publishers only
        phrase = ArabicExpression.objects.create(situation="greetings", arabic="هلا", pronunciation_bn="হালা",
                                                 meaning_bn="স্বাগতম", saudi_equivalent="هلا", status="published")
        r = self.client.patch(f"/api/v1/saudi/expressions/{phrase.pk}/", {"meaning_bn": "x"}, format="json")
        self.assertEqual(r.status_code, 403)
        # Lessons have their own permission check: the same rule must hold there.
        self.assertEqual(self.client.patch(f"/api/v1/lessons/{self.lesson.pk}/", {"title_bn": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client.patch(f"/api/v1/lessons/{self.draft.pk}/", {"title_bn": "নতুন নাম"}, format="json").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/v1/lessons/{self.draft.pk}/").status_code, 403)
        self.client.force_authenticate(self.manager)
        r = self.client.patch(f"/api/v1/saudi/expressions/{phrase.pk}/", {"meaning_bn": "হ্যালো"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_preview_shows_unpublished_dialogue_inside_a_lesson(self):
        d = Dialogue.objects.create(slug="d1", title_bn="সংলাপ", status=PublishStatus.IN_REVIEW, situation="greetings",
                                    register="saudi")
        DialogueLine.objects.create(dialogue=d, order=0, speaker_bn="ক", arabic="هلا", pronunciation_bn="হালা", meaning_bn="স্বাগতম")
        LessonBlock.objects.create(lesson=self.lesson, kind="dialogue", dialogue=d)
        self.login()
        learner_view = self.client.get(f"/api/v1/lessons/{self.lesson.pk}/").data["blocks"][0]["dialogue"]
        self.assertIsNone(learner_view)
        self.client.force_authenticate(self.teacher)
        preview = self.client.get(f"/api/v1/cms/content/lesson/{self.lesson.pk}/preview/").data
        self.assertEqual(preview["item"]["blocks"][0]["dialogue"]["lines"][0]["arabic"], "هلا")
        self.assertEqual(self.client.get(f"/api/v1/cms/content/dialogue/{d.pk}/preview/").data["status"], "in_review")

    def test_dashboard_scopes_site_numbers_to_admins(self):
        self.client.force_authenticate(self.teacher)
        data = self.client.get("/api/v1/cms/dashboard/").data
        self.assertEqual(data["content"]["lesson"]["draft"], 1)
        self.assertNotIn("users", data)
        self.client.force_authenticate(user_with("admin1", "admin"))
        self.assertIn("users", self.client.get("/api/v1/cms/dashboard/").data)


@override_settings(STORAGES={**settings.STORAGES,
                             "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class DjangoAdminTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.teacher = user_with("teacher2", "teacher")
        self.manager = user_with("manager2", "content_manager")
        self.draft = Lesson.objects.create(chapter=self.chapter, slug="d", title_bn="খসড়া", order=8)

    def test_content_manager_can_use_the_admin(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/admin/courses/lesson/").status_code, 200)
        self.assertEqual(self.client.get("/admin/accounts/user/").status_code, 403)

    def test_teacher_edits_drafts_but_cannot_publish_in_the_admin(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get(f"/admin/courses/lesson/{self.draft.pk}/change/").status_code, 200)
        page = self.client.get("/admin/courses/lesson/").content.decode()
        self.assertIn("submit_for_review", page)
        self.assertNotIn('value="publish"', page)
        # A published lesson opens read-only (view permission, no change).
        r = self.client.get(f"/admin/courses/lesson/{self.lesson.pk}/change/")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('name="_save"', r.content.decode())
        r = self.client.post("/admin/courses/lesson/", {"action": "submit_for_review", "_selected_action": [self.draft.pk]})
        self.assertEqual(r.status_code, 302)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.status, "in_review")
