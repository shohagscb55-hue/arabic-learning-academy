import { ChatView } from "./chat-view";

export default async function ChatPage({ params }: PageProps<"/ai-teacher/[id]">) {
  const { id } = await params;
  return <ChatView id={id} />;
}
