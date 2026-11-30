import { router } from "expo-router";
import { Pressable } from "react-native";

import { Arabic, Card, ErrorView, H, Loading, OfflineBanner, Screen, T } from "@/components/ui";
import type { CourseList } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function CoursesScreen() {
  const { data, offline, error, isLoading, mutate } = useApi<CourseList[]>("courses/");
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => mutate()} />;
  return (
    <Screen>
      <OfflineBanner offline={offline} />
      {data.map((c) => {
        const percent = c.lesson_count ? Math.round((100 * c.completed_count) / c.lesson_count) : 0;
        return (
          <Pressable key={c.slug} accessibilityRole="button" onPress={() => router.push(`/course/${c.slug}`)}>
            <Card>
              {!!c.title_ar && <Arabic size={20}>{c.title_ar}</Arabic>}
              <H level={2}>{c.title_bn}</H>
              {!!c.description_bn && <T muted size={14}>{c.description_bn}</T>}
              <T size={14}>{c.completed_count}/{c.lesson_count} পাঠ সম্পন্ন · {percent}%</T>
            </Card>
          </Pressable>
        );
      })}
    </Screen>
  );
}
