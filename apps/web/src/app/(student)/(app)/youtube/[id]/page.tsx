import { VideoView } from "./video-view";

export default async function VideoPage({ params }: PageProps<"/youtube/[id]">) {
  const { id } = await params;
  return <VideoView id={id} />;
}
