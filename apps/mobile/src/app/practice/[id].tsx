import { router, useLocalSearchParams } from "expo-router";
import { useState } from "react";

import { QuestionRunner } from "@/components/question-runner";
import { Button, Card, ErrorView, H, Loading, Screen, T } from "@/components/ui";
import { errorText, post } from "@/lib/api";
import type { Exercise, Lesson } from "@/lib/types";
import { useApi } from "@/lib/use-api";

type Finish = { percent: number; passed: boolean; message_bn: string };

/** Practice for a lesson (route param = lesson id). Needs a connection: answers are graded on the server. */
export default function PracticeScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data: lesson } = useApi<Lesson>(`lessons/${id}/`);
  const exId = lesson?.exercises.find((e) => e.question_count > 0)?.id;
  const { data: exercise, error, isLoading } = useApi<Exercise>(exId ? `exercises/${exId}/` : null);
  const [finish, setFinish] = useState<Finish | null>(null);
  const [finishError, setFinishError] = useState<string | null>(null);

  if (!lesson || isLoading) return <Loading />;
  if (!exId) return <ErrorView message="এই পাঠে কোনো অনুশীলন নেই।" />;
  if (error || !exercise) return <ErrorView message={error?.messageBn ?? "অনুশীলন লোড করা যায়নি।"} />;

  if (finish || finishError) {
    return (
      <Screen>
        <Card>
          <H level={2}>{finish ? `${finish.percent}%` : "ফলাফল"}</H>
          <T>{finish?.message_bn ?? finishError}</T>
          <Button title="পাঠে ফিরে যান" variant="outline" onPress={() => router.back()} />
          {finish?.passed && lesson.neighbours.next && (
            <Button title="পরের পাঠ" onPress={() => router.replace(`/lesson/${lesson.neighbours.next}`)} />
          )}
        </Card>
      </Screen>
    );
  }
  return (
    <Screen>
      <H level={2}>{exercise.title_bn}</H>
      <QuestionRunner
        questions={exercise.questions}
        onDone={async () => {
          try {
            setFinish(await post<Finish>(`exercises/${exercise.id}/finish/`));
          } catch (e) {
            setFinishError(errorText(e));
          }
        }}
      />
    </Screen>
  );
}
