import { CourseView } from "@/components/course-view";

export default async function CoursePage({ params }: PageProps<"/courses/[slug]">) {
  const { slug } = await params;
  return <CourseView slug={slug} />;
}
