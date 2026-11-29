import { CultureTopicView } from "./topic-view";

export default async function CultureTopicPage({ params }: PageProps<"/culture/[slug]">) {
  const { slug } = await params;
  return <CultureTopicView slug={slug} />;
}
