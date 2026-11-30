import { useState } from "react";

import { QuestionRunner } from "@/components/question-runner";
import { Button, Card, ErrorView, H, Loading, Screen, T } from "@/components/ui";
import type { Revision } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export default function RevisionScreen() {
  const { data, error, isLoading, mutate } = useApi<Revision>("revision/?limit=10");
  const [running, setRunning] = useState(false);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorView message={error?.messageBn ?? "লোড করা যায়নি।"} onRetry={() => mutate()} />;

  if (running && data.questions.length) {
    return (
      <Screen>
        <QuestionRunner questions={data.questions.map((q) => q.question)} onDone={() => { setRunning(false); void mutate(); }} />
      </Screen>
    );
  }
  return (
    <Screen>
      <H>রিভিশন</H>
      <T muted>যে প্রশ্নে ভুল হয়েছিল সেগুলো ১, ২, ৪, ৮ ও ১৬ দিন পর পর আবার আসে।</T>
      <Card>
        <T bold size={20}>আজকের প্রশ্ন: {data.due_questions}</T>
        <T muted>রিভিশনে আছে {data.in_revision} · আয়ত্ত {data.mastered}</T>
        {data.questions.length > 0 ? (
          <Button title={`শুরু করুন (${data.questions.length}টি)`} variant="accent" onPress={() => setRunning(true)} testID="start-revision" />
        ) : (
          <T>{data.next_due_date ? `পরের রিভিশন: ${data.next_due_date}` : "অনুশীলনে কোনো প্রশ্ন ভুল হলে সেটি এখানে আসবে।"}</T>
        )}
      </Card>
      <Card>
        <T bold>জমানো শব্দ রিভিশন: {data.due_words}টি</T>
      </Card>
    </Screen>
  );
}
