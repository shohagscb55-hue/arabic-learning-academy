import { router } from "expo-router";
import { useState } from "react";
import { Pressable, View } from "react-native";

import { Button, Card, ErrorView, H, Loading, Screen, T, useTheme } from "@/components/ui";
import { errorText, post } from "@/lib/api";
import type { AIConversation, AIUsage, Paginated } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const MODES: [AIConversation["mode"], string, string][] = [
  ["free", "💬 প্রশ্ন করুন", "যেকোনো শব্দ বা বাক্য বাংলায় বুঝে নিন"],
  ["quiz", "✍️ অনুশীলন", "একটি একটি করে প্রশ্ন"],
  ["roleplay", "🎭 সৌদি কথোপকথন", "ট্যাক্সি, দোকান, অফিস"],
  ["grammar", "🧩 ব্যাকরণ ও সংশোধন", "বাক্য লিখুন, ভুল ঠিক করে দেবে"],
  ["pronunciation", "🗣️ উচ্চারণ", "কঠিন আওয়াজ শিখুন"],
  ["review", "🔁 ভুলগুলো ঝালাই", "আপনার সাম্প্রতিক ভুল থেকে"],
];
const SCENARIOS: [string, string][] = [["taxi", "🚕 ট্যাক্সি"], ["shop", "🛒 দোকান"], ["restaurant", "🍽️ রেস্টুরেন্ট"],
  ["manager", "👔 ম্যানেজার"], ["doctor", "🏥 ক্লিনিক"], ["colleague", "🤝 সহকর্মী"]];

export default function AIHome() {
  const t = useTheme();
  const [mode, setMode] = useState<AIConversation["mode"]>("free");
  const [scenario, setScenario] = useState("taxi");
  const [error, setError] = useState<string | null>(null);
  const list = useApi<Paginated<AIConversation>>("ai/conversations/");
  const usage = useApi<AIUsage>("ai/usage/");

  async function start() {
    setError(null);
    try {
      const c = await post<AIConversation>("ai/conversations/", mode === "roleplay" ? { mode, scenario } : { mode });
      router.push(`/ai/${c.id}`);
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <Screen>
      {usage.data && <T muted size={14}>আজ বাকি: {usage.data.messages_left}/{usage.data.message_limit}টি বার্তা</T>}
      <Card>
        <H level={2}>নতুন আলাপ</H>
        {MODES.map(([key, title, desc]) => (
          <Pressable key={key} accessibilityRole="radio" accessibilityState={{ selected: mode === key }} onPress={() => setMode(key)}
                     style={{ borderWidth: 2, borderRadius: 12, padding: 10, borderColor: mode === key ? t.accent : t.border }}>
            <T bold>{title}</T>
            <T muted size={13}>{desc}</T>
          </Pressable>
        ))}
        {mode === "roleplay" && (
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
            {SCENARIOS.map(([k, v]) => (
              <Pressable key={k} onPress={() => setScenario(k)}
                         style={{ borderWidth: 1, borderRadius: 16, paddingHorizontal: 10, paddingVertical: 4,
                                  borderColor: scenario === k ? t.accent : t.border }}>
                <T size={14}>{v}</T>
              </Pressable>
            ))}
          </View>
        )}
        {error && <T style={{ color: t.danger }}>{error}</T>}
        <Button title="শুরু করুন" variant="accent" onPress={start} />
      </Card>
      <H level={2}>আগের আলাপ</H>
      {list.isLoading ? <Loading /> : list.error ? <ErrorView message={list.error.messageBn} /> : (
        (list.data?.results ?? []).map((c) => (
          <Pressable key={c.id} onPress={() => router.push(`/ai/${c.id}`)}>
            <Card><T>{c.title || "নতুন আলাপ"}</T><T muted size={13}>{c.mode_label}</T></Card>
          </Pressable>
        ))
      )}
    </Screen>
  );
}
