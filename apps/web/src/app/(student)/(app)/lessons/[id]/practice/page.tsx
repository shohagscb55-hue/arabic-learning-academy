import { PracticeView } from "./practice-view";

export default async function PracticePage({ params }: PageProps<"/lessons/[id]/practice">) {
  const { id } = await params;
  return <PracticeView id={id} />;
}
