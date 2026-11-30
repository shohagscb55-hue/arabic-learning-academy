import { router } from "expo-router";
import { View } from "react-native";

import { WordRow } from "@/components/content";
import { Arabic, Button, Card, ErrorView, H, Loading, OfflineBanner, Screen, T } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import type { Dashboard } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function HomeScreen() {
  const { user } = useAuth();
  const { data, offline, error, isLoading, mutate } = useApi<Dashboard>("progress/dashboard/");
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => mutate()} />;

  return (
    <Screen>
      <OfflineBanner offline={offline} />
      <Arabic size={24}>السَّلَامُ عَلَيْكُم</Arabic>
      <H>আস-সালামু আলাইকুম, {user?.display_name || user?.username}!</H>
      <View style={{ flexDirection: "row", gap: 10 }}>
        <Card style={{ flex: 1 }}><T bold size={22}>🔥 {data.streak.current}</T><T muted size={13}>দিনের ধারা</T></Card>
        <Card style={{ flex: 1 }}><T bold size={22}>{data.today.percent}%</T><T muted size={13}>আজকের লক্ষ্য</T></Card>
        <Card style={{ flex: 1 }}><T bold size={22}>{data.words_due}</T><T muted size={13}>শব্দ রিভিশন</T></Card>
      </View>
      {data.next_lesson && (
        <Card>
          <T muted size={13}>পরের পাঠ · {data.next_lesson.course_title_bn}</T>
          <H level={2}>{data.next_lesson.title_bn}</H>
          <T muted size={14}>প্রায় {data.next_lesson.estimated_minutes} মিনিট</T>
          <Button title="পাঠ শুরু করুন" variant="accent" onPress={() => router.push(`/lesson/${data.next_lesson!.id}`)} testID="next-lesson" />
        </Card>
      )}
      {data.daily_vocabulary.length > 0 && (
        <Card>
          <H level={2}>আজকের শব্দ</H>
          {data.daily_vocabulary.map((w) => <WordRow key={w.id} w={w} />)}
        </Card>
      )}
      {data.weak_topics.length > 0 && (
        <Card>
          <H level={2}>দুর্বল বিষয়</H>
          {data.weak_topics.map((w) => <T key={w.topic}>{w.topic} — {w.accuracy}% সঠিক</T>)}
          <Button title="রিভিশন করুন" variant="outline" onPress={() => router.push("/revision")} />
        </Card>
      )}
    </Screen>
  );
}
