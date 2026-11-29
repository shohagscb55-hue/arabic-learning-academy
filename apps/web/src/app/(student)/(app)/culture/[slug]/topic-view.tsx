"use client";

import { ExternalLink } from "lucide-react";
import Link from "next/link";

import { ExpressionCard } from "@/components/cards";
import { LessonMarkdown } from "@/components/lesson-markdown";
import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Card, CardContent } from "@/components/ui/card";
import { useApi } from "@/lib/api";
import type { CulturalTopic } from "@/lib/types";

function bnDate(iso: string | null) {
  return iso ? new Intl.DateTimeFormat("bn-BD", { day: "numeric", month: "long", year: "numeric" }).format(new Date(`${iso}T00:00:00`)) : "—";
}

export function CultureTopicView({ slug }: { slug: string }) {
  const { data: t, error, isLoading, mutate } = useApi<CulturalTopic>(`culture/topics/${slug}/`);
  if (isLoading) return <LoadingState rows={3} />;
  if (error || !t) return <ErrorState error={error} onRetry={() => mutate()} />;
  return (
    <div className="space-y-5">
      <Link href="/culture" className="text-sm text-muted-foreground hover:underline">← সৌদি সংস্কৃতি</Link>
      <PageHeader title={t.title_bn} titleAr={t.title_ar} description={`${t.kind_label === "Legal requirement" ? "⚖️ আইনি বিষয়" : "🤝 সামাজিক রীতি"} · ${t.category_label}`} />
      {t.kind === "legal" && (
        <Card className={t.review_status === "verified" ? "border-emerald/40" : "border-amber-400"}>
          <CardContent className="space-y-1 text-sm">
            <p className="font-semibold">
              {t.review_status === "verified" && `✓ সরকারি সূত্রে যাচাই করা হয়েছে: ${bnDate(t.source_checked_on)} · পরের যাচাই: ${bnDate(t.review_due_on)}`}
              {t.review_status === "review_due" && `⚠️ শেষ যাচাই ${bnDate(t.source_checked_on)} — আবার যাচাইয়ের সময় পেরিয়ে গেছে (${bnDate(t.review_due_on)})। নিয়ম বদলে থাকতে পারে।`}
              {t.review_status === "unverified" && "⚠️ এই তথ্য এখনো সরকারি সূত্রে যাচাই করা হয়নি।"}
            </p>
            <p className="text-muted-foreground">আইন বদলাতে পারে। সিদ্ধান্ত নেওয়ার আগে সরকারি সূত্রটি দেখে নিন।</p>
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
