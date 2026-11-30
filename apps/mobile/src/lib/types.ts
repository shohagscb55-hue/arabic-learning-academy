/** Types generated from docs/api/openapi.yaml (`npm run api:types`). Re-exported under short names. */
import type { components } from "./api-schema";

type S = components["schemas"];

export type User = S["User"];
export type Session = S["Session"];
export type Dashboard = S["Dashboard"];
export type CourseList = S["CourseList"];
export type CourseDetail = S["CourseDetail"];
export type LessonSummary = S["LessonList"];
export type Lesson = S["LessonDetail"];
export type LessonBlock = S["LessonBlock"];
export type Vocabulary = S["Vocabulary"];
export type Expression = S["ArabicExpression"];
export type Dialogue = S["Dialogue"];
export type Audio = S["AudioResource"];
export type Exercise = S["Exercise"];
export type Question = S["QuestionPublic"];
export type GradeResult = S["GradeResult"];
export type Revision = S["Revision"];
export type SavedWord = S["SavedWord"];
export type AIConversation = S["AIConversation"];
export type AIConversationDetail = S["AIConversationDetail"];
export type AIMessage = S["AIMessage"];
export type AIUsage = S["AIUsageToday"];
export type AppVersion = S["AppVersion"];

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };
