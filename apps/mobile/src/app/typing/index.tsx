import { router, useFocusEffect } from "expo-router";
import { useCallback, useEffect } from "react";
import { Pressable, View } from "react-native";

import { DifficultLetters, Tiles, bn } from "@/components/typing";
import { Arabic, Button, Card, ErrorView, H, Loading, OfflineBanner, Screen, T, useTheme } from "@/components/ui";
import type { components } from "@/lib/api-schema";
import { releaseSounds } from "@/lib/letter-sound";
import { useApi } from "@/lib/use-api";

type Lesson = components["schemas"]["TypingLesson"];
type Stats = components["schemas"]["TypingStats"];

/** Arabic typing: progress, the letters that go wrong most, and the 8-level course. */
export default function TypingHome() {
  const t = useTheme();
  const { data: lessons, error, isLoading, offline, mutate } = useApi<Lesson[]>("typing/lessons/");
  const { data: stats, mutate: reloadStats } = useApi<Stats>("typing/stats/");
  useEffect(() => () => releaseSounds(), []);
  // Back from a lesson or test: show the new ✅ and results.
  useFocusEffect(useCallback(() => { void mutate(); void reloadStats(); }, [mutate, reloadStats]));

  if (isLoading) return <Loading />;
  if (error || !lessons) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => { void mutate(); void reloadStats(); }} />;

  const levels = new Map<number, Lesson[]>();
  for (const l of lessons) levels.set(l.level, [...(levels.get(l.level) ?? []), l]);

  return (
    <Screen>
      <OfflineBanner offline={offline} />
      <Card>
        <H level={2}>আরবি টাইপিং</H>
        <T muted size={14}>প্রতিটি অক্ষর চাপলেই তার নাম শুনবেন। ৮টি স্তরে বর্ণমালা থেকে বাক্য পর্যন্ত।</T>
        <View style={{ flexDirection: "row", gap: 8 }}>
          <View style={{ flex: 1 }}><Button title="টাইপিং টেস্ট" variant="accent" onPress={() => router.push("/typing/test")} testID="open-test" /></View>
          <View style={{ flex: 1 }}><Button title="মুক্ত লেখা" variant="outline" onPress={() => router.push("/typing/free")} testID="open-free" /></View>
        </View>
      </Card>

      {stats && stats.sessions > 0 && (
        <Card>
          <H level={3}>আপনার অগ্রগতি</H>
          <Tiles items={[
            [`${bn(stats.lessons_completed)}/${bn(stats.lessons_total)}`, "শেষ করা পাঠ"],
            [stats.best_test_wpm == null ? "—" : bn(Number(stats.best_test_wpm).toFixed(1)), "টেস্টে সেরা গতি", "শব্দ/মিনিট"],
            [stats.recent_test_accuracy == null ? "—" : `${bn(Number(stats.recent_test_accuracy).toFixed(0))}%`, "সাম্প্রতিক নির্ভুলতা"],
            [bn(stats.practice_minutes), "মোট অনুশীলন", "মিনিট"],
          ]} />
          <H level={3}>যে অক্ষরগুলোতে বেশি ভুল হয়</H>
          <DifficultLetters letters={stats.difficult_letters} />
        </Card>
      )}

      {[...levels].map(([level, items]) => (
        <Card key={level}>
          <H level={3}>স্তর {bn(level)}: {items[0].level_label}</H>
          {items.map((l) => (
            <Pressable key={l.id} accessibilityRole="button" testID={`lesson-${l.id}`}
                       onPress={() => router.push(l.target_text ? `/typing/lesson/${l.id}` : "/typing/free")}
                       style={({ pressed }) => ({ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8,
                                                  borderTopWidth: 1, borderColor: t.border, opacity: pressed ? 0.6 : 1 })}>
              <T size={20}>{l.progress?.completed ? "✅" : "⚪"}</T>
              <View style={{ flex: 1 }}>
                <T bold size={15}>{l.title_bn}</T>
                {!!l.target_text && <Arabic size={18} style={{ color: t.muted }}>{l.target_text}</Arabic>}
                {l.progress && (
                  <T muted size={12}>
                    সেরা: {bn(Number(l.progress.best_speed).toFixed(1))} শব্দ/মিনিট · {bn(Number(l.progress.best_accuracy).toFixed(0))}% নির্ভুল
                  </T>
                )}
              </View>
            </Pressable>
          ))}
        </Card>
      ))}
    </Screen>
  );
}
