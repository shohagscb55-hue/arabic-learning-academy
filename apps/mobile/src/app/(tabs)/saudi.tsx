import { useState } from "react";
import { Pressable, ScrollView, View } from "react-native";

import { PhraseCard } from "@/components/content";
import { ErrorView, Loading, OfflineBanner, Screen, T, useTheme } from "@/components/ui";
import type { Expression, Paginated } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export const SITUATIONS: [string, string][] = [
  ["greetings", "সালাম"], ["introduction", "পরিচয়"], ["questions", "প্রশ্ন"], ["courtesy", "ভদ্রতা"],
  ["shopping", "কেনাকাটা"], ["restaurant", "রেস্তোরাঁ"], ["transport", "ট্যাক্সি"], ["directions", "পথ"],
  ["workplace", "কর্মস্থল"], ["manager", "ম্যানেজার"], ["customer", "গ্রাহক"], ["colleague", "সহকর্মী"],
  ["appointment", "অ্যাপয়েন্টমেন্ট"], ["emergency", "জরুরি"],
];

export default function SaudiScreen() {
  const t = useTheme();
  const [situation, setSituation] = useState("greetings");
  const { data, offline, error, isLoading, mutate } = useApi<Paginated<Expression>>(`saudi/expressions/?situation=${situation}&page_size=100`);
  const phrases = (data?.results ?? []).filter((e) => e.variant_of === null);

  return (
    <Screen>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>
        {SITUATIONS.map(([key, label]) => (
          <Pressable key={key} accessibilityRole="tab" accessibilityState={{ selected: situation === key }} onPress={() => setSituation(key)}
                     style={{ borderWidth: 1, borderRadius: 20, paddingHorizontal: 12, paddingVertical: 6,
                              borderColor: situation === key ? t.accent : t.border, backgroundColor: situation === key ? t.accentSoft : t.card }}>
            <T size={14}>{label}</T>
          </Pressable>
        ))}
      </ScrollView>
      <OfflineBanner offline={offline} />
      {isLoading ? <Loading /> : error ? <ErrorView message={error.messageBn} onRetry={() => mutate()} /> : (
        <View style={{ gap: 10 }}>{phrases.map((e) => <PhraseCard key={e.id} e={e} />)}</View>
      )}
    </Screen>
  );
}
