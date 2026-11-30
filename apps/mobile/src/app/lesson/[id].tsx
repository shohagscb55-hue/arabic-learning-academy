import { Stack, router, useLocalSearchParams } from "expo-router";
import { useEffect, useRef } from "react";
import { View } from "react-native";

import { BlockView, PhraseCard, WordRow } from "@/components/content";
import { Markdown } from "@/components/markdown";
import { Arabic, Button, Card, ErrorView, H, Loading, OfflineBanner, Screen, T } from "@/components/ui";
import { post } from "@/lib/api";
import type { Lesson } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function LessonScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data: lesson, offline, error, isLoading, mutate } = useApi<Lesson>(`lessons/${id}/`);
  const marked = useRef(false);

  useEffect(() => {
    if (lesson && lesson.status === "not_started" && !marked.current && !offline) {
      marked.current = true;
      void post("progress/lessons/mark/", { lesson: lesson.id, status: "in_progress" }).catch(() => undefined);
    }
  }, [lesson, offline]);

  if (isLoading) return <Loading />;
  if (error || !lesson) return <ErrorView message={error?.messageBn ?? "পাঠ লোড করা যায়নি।"} onRetry={() => mutate()} />;

  return (
    <Screen>
      <Stack.Screen options={{ title: lesson.title_bn }} />
      <OfflineBanner offline={offline} />
      <T muted size={13}>{lesson.course.title_bn} · {lesson.course.unit_title_bn}</T>
      {!!lesson.title_ar && <Arabic size={28}>{lesson.title_ar}</Arabic>}
      <H>{lesson.title_bn}</H>
      {!!lesson.source_reference && <T muted>📖 {lesson.source_reference}</T>}
      {!!(lesson.explanation || lesson.explanation_bn) && (
        <Card><Markdown>{lesson.explanation || lesson.explanation_bn}</Markdown></Card>
      )}
      {lesson.blocks.length > 0 ? (
        lesson.blocks.map((b) => <BlockView key={b.id} b={b} lessonId={lesson.id} />)
      ) : (
        <>
          {lesson.vocabulary.length > 0 && <Card>{lesson.vocabulary.map((w) => <WordRow key={w.id} w={w} />)}</Card>}
          {lesson.expressions.map((e) => <PhraseCard key={e.id} e={e} />)}
        </>
      )}
      <View style={{ flexDirection: "row", gap: 10 }}>
        {lesson.neighbours.previous && (
          <View style={{ flex: 1 }}><Button title="← আগের পাঠ" variant="outline" onPress={() => router.replace(`/lesson/${lesson.neighbours.previous}`)} /></View>
        )}
        {lesson.neighbours.next && (
          <View style={{ flex: 1 }}><Button title="পরের পাঠ →" variant="outline" onPress={() => router.replace(`/lesson/${lesson.neighbours.next}`)} /></View>
        )}
      </View>
    </Screen>
  );
}
