"use client";

import Link from "next/link";
import { use } from "react";

import { ExpressionCard } from "@/components/cards";
import { DialoguePractice } from "@/components/dialogue-practice";
import { LessonBlocks } from "@/components/lesson-blocks";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useApi } from "@/lib/api";
import type { CulturalTopic, Dialogue, Expression, LessonDetail } from "@/lib/types";

import { Actions, StatusBadge, useIsAuthor, type CmsItem, type CmsList } from "../../cms-shared";

type Preview = { type: string; status: string; item: Record<string, unknown> };
type History = { action: string; by: string; from_status: string; to_status: string; note: string; at: string }[];

export default function CmsPreviewPage({ params }: { params: Promise<{ type: string; id: string }> }) {
  const { type, id } = use(params);
  const { isAuthor, isLoading } = useIsAuthor();
  const preview = useApi<Preview>(isAuthor ? `cms/content/${type}/${id}/preview/` : null);
  const history = useApi<History>(isAuthor ? `cms/content/${type}/${id}/history/` : null);
  const listing = useApi<CmsList>(isAuthor ? `cms/content/?type=${type}` : null);
  const item: CmsItem | undefined = listing.data?.results.find((i) => String(i.id) === id);

  if (isLoading) return <LoadingState />;
  if (!isAuthor) return <EmptyState title="এই অংশ শুধু শিক্ষক ও কনটেন্ট টিমের জন্য।" />;
  if (preview.isLoading) return <LoadingState rows={4} />;
  if (preview.error || !preview.data) return <ErrorState error={preview.error} onRetry={() => preview.mutate()} />;

  const p = preview.data;
  return (
    <div className="space-y-5">
      <Link href="/cms" className="text-sm text-muted-foreground hover:underline">← কনটেন্ট প্যানেল</Link>
      <PageHeader title="প্রিভিউ — শিক্ষার্থী যেভাবে দেখবেন" description={`অবস্থা: `} actions={<StatusBadge status={p.status} />} />
      {item && <Card><CardContent><Actions item={item} onDone={() => { void listing.mutate(); void preview.mutate(); void history.mutate(); }} /></CardContent></Card>}

      <div className="rounded-2xl border-2 border-dashed p-4">
        {p.type === "lesson" && <LessonPreview lesson={p.item as unknown as LessonDetail} />}
        {p.type === "expression" && <ExpressionCard e={p.item as unknown as Expression} practice={false} />}
        {p.type === "dialogue" && <DialoguePractice dialogue={p.item as unknown as Dialogue} />}
        {p.type === "culture" && <CulturePreview topic={p.item as unknown as CulturalTopic} />}
        {p.type === "course" && <h2 className="text-xl font-bold">{String(p.item.title_bn)}</h2>}
      </div>

      <Card>
        <CardHeader><CardTitle>ইতিহাস</CardTitle></CardHeader>
        <CardContent>
          {!history.data?.length ? <p className="text-sm text-muted-foreground">এখনো কোনো পর্যালোচনা হয়নি।</p> : (
            <ol className="space-y-1 text-sm">
              {history.data.map((h, i) => (
                <li key={i}>{new Date(h.at).toLocaleString("bn-BD")} · {h.by} · {h.action} ({h.from_status} → {h.to_status}){h.note && <> — “{h.note}”</>}</li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function LessonPreview({ lesson }: { lesson: LessonDetail }) {
  return (
    <div className="space-y-4">
      {lesson.title_ar && <p dir="rtl" lang="ar" className="arabic text-3xl">{lesson.title_ar}</p>}
      <h2 className="text-2xl font-bold">{lesson.title_bn}</h2>
      {(lesson.explanation || lesson.explanation_bn) && <Card><CardContent><LessonMarkdown>{lesson.explanation || lesson.explanation_bn}</LessonMarkdown></CardContent></Card>}
      <LessonBlocks blocks={lesson.blocks} lessonId={lesson.id} />
    </div>
  );
}

function CulturePreview({ topic }: { topic: CulturalTopic }) {
  return (
    <div className="space-y-3">
      <h2 className="text-2xl font-bold">{topic.title_bn}</h2>
      <LessonMarkdown>{topic.body_bn}</LessonMarkdown>
    </div>
  );
}
