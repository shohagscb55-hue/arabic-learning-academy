"use client";

import { ExternalLink } from "lucide-react";
import Link from "next/link";

import { ExpressionCard } from "@/components/cards";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Card, CardContent } from "@/components/ui/card";
import { useApi } from "@/lib/api";
import type { CulturalTopic } from "@/lib/types";

export function CultureTopicView({ slug }: { slug: string }) {
  const { data: t, error, isLoading, mutate } = useApi<CulturalTopic>(`curriculum/culture/${slug}/`);
  if (isLoading) return <LoadingState rows={3} />;
  if (error || !t) return <ErrorState error={error} onRetry={() => mutate()} />;
  return (
    <div className="space-y-5">
      <Link href="/culture" className="text-sm text-muted-foreground hover:underline">← সৌদি সংস্কৃতি</Link>
      <PageHeader title={t.title_bn} titleAr={t.title_ar} description={`${t.kind_label === "Legal requirement" ? "⚖️ আইনি বিষয়" : "🤝 সামাজিক রীতি"} · ${t.category_label}`} />
      {t.kind === "legal" && (
        <Card className={t.is_verified ? "border-emerald/40" : "border-amber-400"}>
          <CardContent className="space-y-1 text-sm">
            <p className="font-semibold">{t.is_verified ? `✓ সরকারি সূত্রে যাচাই করা হয়েছে: ${t.source_checked_on}` : "⚠️ এই তথ্য এখনো সরকারি সূত্রে যাচাই করা হয়নি।"}</p>
            {t.source_url && (
              <a href={t.source_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-emerald underline">
                {t.source_name || t.source_url} <ExternalLink className="size-3" />
              </a>
            )}
          </CardContent>
        </Card>
      )}
      <Card><CardContent><LessonMarkdown>{t.body_bn}</LessonMarkdown></CardContent></Card>
      {t.key_phrases.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-xl font-bold">এই প্রসঙ্গে দরকারি বাক্য</h2>
          <div className="grid gap-3 lg:grid-cols-2">{t.key_phrases.map((e) => <ExpressionCard key={e.id} e={e} practice={false} />)}</div>
        </section>
      )}
    </div>
  );
}
