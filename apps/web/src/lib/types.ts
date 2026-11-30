export type Level = "beginner" | "intermediate" | "advanced";
export type LessonStatus = "not_started" | "in_progress" | "completed";
export type Register = "fusha" | "saudi" | "both";
export type Region = "general" | "najdi" | "hijazi" | "eastern" | "southern";

export interface Profile {
  photo_url: string | null;
  interface_language: "bn" | "en" | "ar";
  address_form: "m" | "f";
  native_language: string;
  nationality: string;
  current_country: string;
  arabic_level: "absolute_beginner" | "beginner" | "intermediate" | "advanced";
  english_level: "none" | "basic" | "good";
  goals: string[];
  show_english: boolean;
  show_harakat: boolean;
  daily_target_minutes: number;
  speech_rate: number;
  ai_difficulty: number;
  updated_at?: string;
}

export interface User {
  id: number;
  username: string;
  email: string | null;
  phone: string | null;
  display_name: string;
  email_verified: boolean;
  phone_verified: boolean;
  roles: string[];
  has_password: boolean;
  /** Anonymous guest account (guest mode): no e-mail, phone or password. */
  is_guest?: boolean;
  is_staff: boolean;
  date_joined: string;
  profile: Profile;
}

export interface Audio {
  id: number;
  file: string;
  purpose: "main" | "example";
  source: "recorded" | "tts";
  provider: string;
  speaker: string;
  dialect: Register;
  attribution: string;
  commercial_use_allowed: boolean;
  license_note: string;
}

export interface Vocabulary {
  id: number;
  lesson: number | null;
  arabic: string;
  arabic_plain: string;
  pronunciation_bn: string;
  meaning_bn: string;
  meaning_en: string;
  part_of_speech: string;
  gender: "m" | "f" | "";
  plural_arabic: string;
  root: string;
  register: Register;
  example_arabic: string;
  example_bn: string;
  topic: string;
  level: Level;
  audio: Audio[];
  is_saved: boolean;
}

export interface Expression {
  id: number;
  lesson: number | null;
  situation: string;
  situation_label: string;
  register: Register;
  register_label: string;
  region: Region;
  region_label: string;
  arabic: string;
  pronunciation_bn: string;
  meaning_bn: string;
  meaning_en: string;
  example_arabic: string;
  example_pronunciation_bn: string;
  example_bn: string;
  fusha_equivalent: string;
  saudi_equivalent: string;
  usage_note_bn: string;
  level: Level;
  audio: Audio[];
  /** Set on a regional form: the main phrase it belongs to. */
  variant_of: number | null;
  /** Published regional forms of this phrase (only on main phrases). */
  variants: ExpressionVariant[];
}

export interface ExpressionVariant {
  id: number;
  arabic: string;
  pronunciation_bn: string;
  region: string;
  region_label: string;
  audio: Audio[];
}

export type ReviewStatus = "not_required" | "unverified" | "verified" | "review_due";

export interface LessonSummary {
  id: number;
  chapter: number;
  slug: string;
  /** Title in the requested language (falls back to Bengali). */
  title: string;
  title_bn: string;
  title_ar: string;
  title_en: string;
  skill: string;
  topic: string;
  order: number;
  estimated_minutes: number;
  book_volume: number | null;
  source_reference: string;
  status: LessonStatus;
  is_own: boolean;
}

export interface LessonDetail extends LessonSummary {
  explanation_bn: string;
  explanation_en: string;
  vocabulary: Vocabulary[];
  expressions: Expression[];
  audio: Audio[];
  exercises: { id: number; title_bn: string; kind: string; question_count: number }[];
  course: { id: number; slug: string; title_bn: string; track: string; unit_title_bn: string; chapter_title_bn: string };
  explanation: string;
  available_languages: string[];
  dialogues: Dialogue[];
  neighbours: { previous: number | null; next: number | null };
  blocks: LessonBlock[];
  toc_entry: number | null;
}

export type BlockKind = "text" | "grammar" | "tip" | "vocabulary" | "expressions" | "dialogue" | "audio" | "exercise" | "revision";

/** One typed piece of a lesson body (localized; body_language says which language the text is in). */
export interface LessonBlock {
  id: number;
  kind: BlockKind;
  order: number;
  title: string;
  body: string;
  body_language: "bn" | "en" | "ar";
  vocabulary: Vocabulary[];
  expressions: Expression[];
  dialogue: Dialogue | null;
  exercise: { id: number; title_bn: string; kind: string; question_count: number } | null;
  audio: Audio | null;
  review: { id: number; title: string; words: Vocabulary[] }[];
}

export interface TocEntry {
  id: number;
  volume: number;
  number: number;
  title_ar: string;
  title_bn: string;
  page_start: number | null;
  page_end: number | null;
  verified: boolean;
  reference: string;
}

export interface Revision {
  due_questions: number;
  due_words: number;
  in_revision: number;
  mastered: number;
  next_due_date: string | null;
  questions: { box: number; lapses: number; question: Question }[];
  weak_topics: { topic: string; answered: number; accuracy: number }[];
}

export interface Chapter {
  id: number;
  unit: number;
  slug: string;
  title_bn: string;
  title_ar: string;
  description_bn: string;
  order: number;
  book_volume: number | null;
  source_page_range: string;
  textbook_verified: boolean;
  lessons: LessonSummary[];
}

export interface Unit {
  id: number;
  course: number;
  slug: string;
  title_bn: string;
  title_ar: string;
  description_bn: string;
  order: number;
  chapters: Chapter[];
}

export interface DialogueLine {
  id: number;
  order: number;
  speaker_bn: string;
  arabic: string;
  pronunciation_bn: string;
  meaning_bn: string;
  meaning_en: string;
}

export interface Dialogue {
  id: number;
  slug: string;
  title_bn: string;
  title_ar: string;
  register: Register;
  region: Region;
  region_label: string;
  lines: DialogueLine[];
}

export interface Course {
  id: number;
  track: "foundations" | "madinah" | "bayna_yadayk" | "saudi" | "fusha";
  slug: string;
  book: number | null;
  title_bn: string;
  title_ar: string;
  title_en: string;
  description_bn: string;
  level: Level;
  order: number;
  lesson_count: number;
  completed_count: number;
  units?: Unit[];
}

export interface BookVolume {
  id: number;
  book: number;
  number: number;
  part: number | null;
  title_en: string;
  title_bn: string;
  edition: number | null;
  level: Level;
  lesson_count: number;
  toc_count: number;
  toc_verified: boolean;
}

export interface Book {
  id: number;
  series: string;
  slug: string;
  title_en: string;
  title_ar: string;
  title_bn: string;
  authors: string;
  publisher: string;
  description_bn: string;
  copyright_note_bn: string;
  volumes: BookVolume[];
}

export interface Question {
  id: number;
  kind: string;
  kind_label: string;
  prompt_bn: string;
  arabic_text: string;
  audio_text: string;
  topic: string;
  skill: string;
  difficulty: number;
  points: number;
  answer_mode: "choice" | "text" | "tokens";
  options: { id: number; text: string }[];
  tokens: string[];
}

export interface Exercise {
  id: number;
  lesson: number | null;
  title_bn: string;
  instructions_bn: string;
  kind: string;
  question_count: number;
  questions: Question[];
}

export interface GradeResult {
  is_correct: boolean;
  feedback_bn: string;
  explanation_bn: string;
  correct_answers: string[];
  near_miss: boolean;
}

export interface Exam {
  id: number;
  title_bn: string;
  description_bn: string;
  kind: string;
  kind_label: string;
  time_limit_minutes: number | null;
  pass_percent: number;
  week_start: string | null;
  question_count: number;
  best_percent: number | null;
  questions?: Question[];
}

export interface ExamAttempt {
  id: number;
  exam: number;
  exam_title_bn: string;
  created_at: string;
  submitted_at: string | null;
  score: number;
  max_score: number;
  percent: number;
  passed: boolean;
}

export interface ExamResult extends ExamAttempt {
  results: (GradeResult & { question: number; prompt_bn: string; arabic_text: string; your_answer: string })[];
  late: boolean;
  message_bn: string;
}

export interface DailyGoal {
  date: string;
  targets: Record<string, number>;
  minutes_done: Record<string, number>;
  words_learned: number;
  lessons_completed: number;
  questions_answered: number;
  questions_correct: number;
  percent: number;
  is_complete: boolean;
  total_target: number;
  total_done: number;
}

export interface WeakTopic {
  topic: string;
  accuracy: number;
  answered: number;
}

export interface Dashboard {
  today: DailyGoal;
  streak: { current: number; longest: number; last_active_date: string | null; is_alive: boolean };
  next_lesson: { id: number; title_bn: string; course_title_bn: string; course_slug: string; estimated_minutes: number } | null;
  daily_vocabulary: Vocabulary[];
  words_due: number;
  saved_words: number;
  lessons_completed: number;
  weak_topics: WeakTopic[];
  week: { date: string; percent: number }[];
}

export interface SavedWord {
  id: number;
  vocabulary: number;
  vocabulary_detail: Vocabulary;
  box: number;
  due_date: string;
  correct_count: number;
  wrong_count: number;
  last_reviewed_at: string | null;
  personal_note_bn: string;
  is_mastered: boolean;
  created_at: string;
}

export interface Note {
  id: number;
  title: string;
  body: string;
  lesson: number | null;
  lesson_title_bn: string | null;
  video: number | null;
  video_title: string | null;
  pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface Video {
  id: number;
  youtube_id: string;
  url: string;
  title: string;
  channel: string;
  level: Level;
  category: string;
  category_label: string;
  topic: string;
  thumbnail_url: string;
  notes_bn: string;
  transcript: string;
  watched: boolean;
  favorite: boolean;
  is_own: boolean;
  created_at: string;
}

export interface CulturalTopic {
  id: number;
  slug: string;
  kind: "custom" | "legal";
  kind_label: string;
  category: string;
  category_label: string;
  title_bn: string;
  title_ar: string;
  title_en: string;
  body_bn: string;
  key_phrases: Expression[];
  source_name: string;
  source_url: string;
  source_checked_on: string | null;
  is_verified: boolean;
  review_status: ReviewStatus;
  review_due_on: string | null;
}

export interface AIMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  input_mode: "text" | "speech";
  created_at: string;
}

export interface AIConversation {
  id: number;
  title: string;
  mode: "free" | "lesson" | "roleplay" | "quiz" | "grammar" | "pronunciation" | "review";
  mode_label: string;
  scenario: string;
  lesson: number | null;
  lesson_title_bn: string | null;
  created_at: string;
  updated_at: string;
  messages?: AIMessage[];
}

export interface MonthlyReport {
  year: number;
  month: number;
  active_days: number;
  goal_days_completed: number;
  minutes_by_category: Record<string, number>;
  total_minutes: number;
  lessons_completed: number;
  words_learned: number;
  questions_answered: number;
  accuracy_percent: number | null;
  exams: { title_bn: string; percent: number; passed: boolean; date: string }[];
  weak_topics: WeakTopic[];
  words_mastered_total: number;
}
