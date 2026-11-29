import { LessonView } from "./lesson-view";

export default async function LessonPage({ params }: PageProps<"/lessons/[id]">) {
  const { id } = await params;
  return <LessonView id={id} />;
}
