import { useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, TextInput, View } from "react-native";

import { Markdown } from "@/components/markdown";
import { Button, ErrorView, Loading, T, useTheme } from "@/components/ui";
import { errorText, post } from "@/lib/api";
import type { AIConversationDetail, AIMessage } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function ChatScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const t = useTheme();
  const { data, error, isLoading, mutate } = useApi<AIConversationDetail>(`ai/conversations/${id}/`);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => mutate()} />;

  async function send() {
    const content = text.trim();
    if (!content) return;
    setSending(true);
    setSendError(null);
    try {
      await post<AIMessage>(`ai/conversations/${id}/send/`, { content });
      setText("");
      await mutate();
    } catch (e) {
      setSendError(errorText(e));
    } finally {
      setSending(false);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: t.bg }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={{ padding: 16, gap: 10 }}>
        {data.messages.map((m) => (
          <View key={m.id} style={{ alignSelf: m.role === "user" ? "flex-end" : "flex-start", maxWidth: "92%", borderRadius: 14, padding: 12,
                                    backgroundColor: m.role === "user" ? t.accentSoft : t.card, borderWidth: 1, borderColor: t.border }}>
            {m.role === "assistant" ? <Markdown>{m.content}</Markdown> : <T>{m.content}</T>}
          </View>
        ))}
        {data.messages.length === 0 && <T muted>প্রথম বার্তা লিখুন — বাংলা বা আরবিতে।</T>}
      </ScrollView>
      <View style={{ padding: 12, gap: 8, borderTopWidth: 1, borderColor: t.border, backgroundColor: t.card }}>
        {sendError && <T style={{ color: t.danger }}>{sendError}</T>}
        <TextInput value={text} onChangeText={setText} placeholder="লিখুন…" placeholderTextColor={t.muted} multiline
                   style={{ minHeight: 44, maxHeight: 120, borderWidth: 1, borderColor: t.border, borderRadius: 12, padding: 10, color: t.text }} />
        <Button title={sending ? "পাঠানো হচ্ছে…" : "পাঠান"} onPress={send} disabled={sending || !text.trim()} />
      </View>
    </KeyboardAvoidingView>
  );
}
