import { LessonPractice } from "./lesson-practice";

export default async function TypingLessonPage({ params }: PageProps<"/typing/lessons/[id]">) {
  const { id } = await params;
  return <LessonPractice id={id} />;
}
