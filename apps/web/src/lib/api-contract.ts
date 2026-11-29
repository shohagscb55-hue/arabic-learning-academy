/**
 * Compile-time contract check: every API response type generated from docs/api/openapi.yaml must fit
 * the hand-written types the UI uses. If the backend changes a field, `npm run api:types` followed by
 * `tsc` fails here instead of at runtime. (No runtime code.)
 */
import type { components } from "./api-schema";
import type {
  AIConversation, AIMessage, Audio, Book, Course, CulturalTopic, DailyGoal, Dialogue, Exam, ExamAttempt, Exercise,
  Expression, GradeResult, LessonBlock, LessonDetail, LessonSummary, Note, Profile, Question, Revision, SavedWord,
  TocEntry, User, Video, Vocabulary,
} from "./types";

type S = components["schemas"];

/** Fails to compile unless `Generated` is assignable to `HandWritten`. */
type Fits<Generated extends HandWritten, HandWritten> = Generated;

export type ApiContract = [
  Fits<S["AudioResource"], Audio>,
  Fits<S["Vocabulary"], Vocabulary>,
  Fits<S["ArabicExpression"], Expression>,
  Fits<S["Dialogue"], Dialogue>,
  Fits<S["LessonList"], LessonSummary>,
  Fits<S["LessonDetail"], LessonDetail>,
  Fits<S["CourseList"], Course>,
  Fits<S["UserProfile"], Profile>,
  Fits<S["User"], User>,
  Fits<S["DailyGoal"], DailyGoal>,
  Fits<S["QuestionPublic"], Question>,
  Fits<S["Exercise"], Exercise>,
  Fits<S["GradeResult"], GradeResult>,
  Fits<S["ExamList"], Exam>,
  Fits<S["ExamAttempt"], ExamAttempt>,
  Fits<S["SavedWord"], SavedWord>,
  Fits<S["LearningNote"], Note>,
  Fits<S["VideoResource"], Video>,
  Fits<S["CulturalTopic"], CulturalTopic>,
  Fits<S["AIMessage"], AIMessage>,
  Fits<S["AIConversation"], AIConversation>,
  Fits<S["LessonBlock"], LessonBlock>,
  Fits<S["TocEntry"], TocEntry>,
  Fits<S["Revision"], Revision>,
  Fits<S["Book"], Book>,
];
