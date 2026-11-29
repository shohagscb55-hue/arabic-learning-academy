"""Everything the platform stores about one learner, as plain JSON (data-export / portability request)."""
from django.utils import timezone


def _rows(qs, *fields):
    return list(qs.values(*fields))


def export_user_data(user) -> dict:
    from ai_teacher.models import AIConversation, AIMessage
    from examinations.models import ExamAttempt, QuestionResponse
    from progress.models import DailyGoal, LearningNote, LearningProgress, LearningStreak
    from textbooks.models import LessonPageUpload
    from vocabulary.models import SavedWord
    from youtube.models import VideoProgress, VideoResource, VideoWord

    profile = user.profile
    streak = LearningStreak.objects.filter(user=user).values("current", "longest", "last_active_date").first()
    return {
        "exported_at": timezone.now().isoformat(),
        "account": {
            "id": user.pk, "username": user.username, "email": user.email, "phone": user.phone,
            "display_name": user.display_name, "date_joined": user.date_joined, "last_login": user.last_login,
            "email_verified_at": user.email_verified_at, "phone_verified_at": user.phone_verified_at,
            "roles": sorted(user.roles),
        },
        "profile": {f.name: getattr(profile, f.name) for f in profile._meta.fields
                    if f.name not in ("id", "user", "photo")} | {"has_photo": bool(profile.photo)},
        "learning_progress": _rows(LearningProgress.objects.filter(user=user), "lesson_id", "lesson__title_bn", "status",
                                   "best_score_percent", "attempts", "completed_at"),
        "daily_goals": _rows(DailyGoal.objects.filter(user=user), "date", "targets", "minutes_done", "words_learned",
                             "lessons_completed", "questions_answered", "questions_correct"),
        "streak": streak,
        "saved_words": _rows(SavedWord.objects.filter(user=user), "vocabulary__arabic", "vocabulary__meaning_bn", "box",
                             "due_date", "correct_count", "wrong_count", "personal_note_bn"),
        "notes": _rows(LearningNote.objects.filter(user=user), "title", "body", "lesson_id", "video_id", "pinned",
                       "created_at", "updated_at"),
        "question_responses": _rows(QuestionResponse.objects.filter(user=user), "question_id", "response_text",
                                    "is_correct", "created_at"),
        "exam_attempts": _rows(ExamAttempt.objects.filter(user=user), "exam__title_bn", "score", "max_score",
                               "created_at", "submitted_at"),
        "ai_conversations": [
            {"title": c.title, "mode": c.mode, "scenario": c.scenario, "created_at": c.created_at,
             "messages": _rows(AIMessage.objects.filter(conversation=c), "role", "content", "input_mode", "created_at")}
            for c in AIConversation.objects.filter(user=user)
        ],
        "videos_added": _rows(VideoResource.objects.filter(added_by=user), "youtube_id", "title", "channel", "notes_bn",
                              "transcript"),
        "video_progress": _rows(VideoProgress.objects.filter(user=user), "video__youtube_id", "watched", "favorite",
                                "watched_at"),
        "video_words": _rows(VideoWord.objects.filter(user=user), "video__youtube_id", "arabic", "pronunciation_bn",
                             "meaning_bn"),
        "textbook_page_uploads": _rows(LessonPageUpload.objects.filter(user=user), "lesson_id", "page_number",
                                       "note_bn", "created_at"),
    }
