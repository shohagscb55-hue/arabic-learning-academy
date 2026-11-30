import { Stack, router, useLocalSearchParams } from "expo-router";
import { Pressable, View } from "react-native";

import { Arabic, Card, ErrorView, H, Loading, OfflineBanner, Screen, T, useTheme } from "@/components/ui";
import type { CourseDetail } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const STATUS = { completed: "✅", in_progress: "🟡", not_started: "⚪" } as const;

export default function CourseScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const t = useTheme();
  const { data, offline, error, isLoading, mutate } = useApi<CourseDetail>(`courses/${slug}/`);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => mutate()} />;
  return (
    <Screen>
      <Stack.Screen options={{ title: data.title_bn }} />
      <OfflineBanner offline={offline} />
      {data.units.map((u) => (
        <View key={u.id} style={{ gap: 8 }}>
          <H level={2}>{u.title_bn}</H>
          {u.chapters.filter((ch) => ch.lessons.length > 0).map((ch) => (
            <Card key={ch.id}>
              {ch.title_bn !== u.title_bn && <T bold>{ch.title_bn}</T>}
              {ch.lessons.map((l) => (
                <Pressable key={l.id} accessibilityRole="button" onPress={() => router.push(`/lesson/${l.id}`)}
                           style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8, borderTopWidth: 1, borderColor: t.border }}>
                  <T>{STATUS[l.status]}</T>
                  <View style={{ flex: 1 }}>
                    <T>{l.title || l.title_bn}</T>
                    {!!l.source_reference && <T muted size={13}>📖 {l.source_reference}</T>}
                  </View>
                  {!!l.title_ar && <Arabic size={18}>{l.title_ar}</Arabic>}
                </Pressable>
              ))}
            </Card>
          ))}
        </View>
      ))}
    </Screen>
  );
}
