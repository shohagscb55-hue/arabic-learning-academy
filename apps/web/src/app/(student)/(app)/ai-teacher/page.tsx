"use client";

import { Bot, MessageSquarePlus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { del, errorMessage, post, useApi, type Paginated } from "@/lib/api";
import { bnNum } from "@/lib/labels";
import type { AIConversation, Course } from "@/lib/types";
import { cn } from "@/lib/utils";

const MODES = [
  { key: "free", title: "প্রশ্ন করুন", desc: "যেকোনো শব্দ, বাক্য বা ব্যাকরণ বাংলায় বুঝে নিন।", emoji: "💬" },
  { key: "quiz", title: "অনুশীলন", desc: "একটি একটি করে প্রশ্ন — আপনার স্তর অনুযায়ী।", emoji: "✍️" },
  { key: "roleplay", title: "সৌদি কথোপকথন", desc: "ট্যাক্সি, দোকান, অফিসে বাস্তব পরিস্থিতিতে কথা বলুন।", emoji: "🎭" },
  { key: "lesson", title: "পাঠ শিখুন", desc: "নির্দিষ্ট একটি পাঠ ধাপে ধাপে শিখুন।", emoji: "📘" },
  { key: "grammar", title: "ব্যাকরণ ও সংশোধন", desc: "আরবি বাক্য লিখুন — ভুল ঠিক করে বাংলায় কারণ বুঝিয়ে দেবে।", emoji: "🧩" },
  { key: "pronunciation", title: "উচ্চারণ অনুশীলন", desc: "কঠিন আওয়াজ (ع ح ق ض…) বলে দেখুন, কীভাবে বলতে হয় শিখুন।", emoji: "🗣️" },
  { key: "review", title: "ভুলগুলো ঝালাই", desc: "আপনার সাম্প্রতিক ভুল, দুর্বল বিষয় আর জমানো শব্দ থেকে প্রশ্ন।", emoji: "🔁" },
] as const;

type Usage = { tier: "free" | "premium"; messages_today: number; message_limit: number; messages_left: number };

const SCENARIOS: [string, string][] = [
  ["taxi", "🚕 ট্যাক্সি"], ["shop", "🛒 দোকান / দরদাম"], ["restaurant", "🍽️ রেস্টুরেন্ট"], ["manager", "👔 ম্যানেজার"],
  ["customer", "🙋 কাস্টমার"], ["colleague", "🤝 সহকর্মী"], ["doctor", "🏥 ক্লিনিক"], ["directions", "🧭 পথ জিজ্ঞেস"], ["neighbour", "🏠 প্রতিবেশী"],
];

function NewConversation() {
  const router = useRouter();
  const initial = (useSearchParams().get("mode") as (typeof MODES)[number]["key"]) || "free";
  const [mode, setMode] = useState<(typeof MODES)[number]["key"]>(initial);
  const [scenario, setScenario] = useState("taxi");
  const [lesson, setLesson] = useState<number | "">("");
  const [busy, setBusy] = useState(false);
  const { data: courses } = useApi<Course[]>(mode === "lesson" ? "courses/" : null);
  const { data: course } = useApi<Course>(mode === "lesson" && courses?.[0] ? `courses/${courses[0].slug}/` : null);
  const [courseSlug, setCourseSlug] = useState<string>("");
  const { data: picked } = useApi<Course>(courseSlug ? `courses/${courseSlug}/` : null);
  const lessons = (picked ?? course)?.units?.flatMap((u) => u.chapters.flatMap((c) => c.lessons)) ?? [];

  async function start() {
    setBusy(true);
    try {
      const body: Record<string, unknown> = { mode };
      if (mode === "roleplay") body.scenario = scenario;
      if (mode === "lesson") body.lesson = lesson || null;
      const c = await post<AIConversation>("ai/conversations/", body);
      router.push(`/ai-teacher/${c.id}`);
    } catch (e) {
      toast.error(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle>নতুন আলাপ শুরু করুন</CardTitle></CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
          {MODES.map((m) => (
            <button key={m.key} onClick={() => setMode(m.key)}
              className={cn("rounded-xl border-2 p-3 text-start transition-colors", mode === m.key ? "border-emerald bg-accent" : "hover:border-emerald/40")}>
              <p className="text-2xl">{m.emoji}</p>
              <p className="font-semibold">{m.title}</p>
              <p className="text-xs text-muted-foreground">{m.desc}</p>
            </button>
          ))}
        </div>
        {mode === "roleplay" && (
          <div className="flex flex-wrap gap-1.5">
            {SCENARIOS.map(([k, v]) => (
              <button key={k} onClick={() => setScenario(k)} className={cn("rounded-full border px-3 py-1 text-sm", scenario === k ? "bg-emerald text-emerald-foreground" : "bg-card")}>{v}</button>
            ))}
          </div>
        )}
        {mode === "lesson" && (
          <div className="flex flex-col gap-2 sm:flex-row">
            <select className="h-10 rounded-lg border bg-background px-2" value={courseSlug || courses?.[0]?.slug || ""} onChange={(e) => { setCourseSlug(e.target.value); setLesson(""); }} aria-label="কোর্স">
              {courses?.map((c) => <option key={c.slug} value={c.slug}>{c.title_bn}</option>)}
            </select>
            <select className="h-10 flex-1 rounded-lg border bg-background px-2" value={lesson} onChange={(e) => setLesson(Number(e.target.value) || "")} aria-label="পাঠ">
              <option value="">— পাঠ বেছে নিন —</option>
              {lessons.map((l) => <option key={l.id} value={l.id}>{l.title_bn}</option>)}
            </select>
          </div>
        )}
        <Button size="lg" onClick={start} disabled={busy || (mode === "lesson" && !lesson)} className="bg-emerald text-emerald-foreground hover:bg-emerald/90">
          <MessageSquarePlus /> শুরু করুন
        </Button>
      </CardContent>
    </Card>
  );
}

export default function AITeacherPage() {
  const { data, error, isLoading, mutate } = useApi<Paginated<AIConversation>>("ai/conversations/");
  const { data: status } = useApi<{ is_live: boolean }>("ai/status/");
  const { data: usage } = useApi<Usage>("ai/usage/");
  return (
    <div className="space-y-5">
      <PageHeader titleAr="المُعَلِّم الذَّكِي" title="AI শিক্ষক" description="উস্তাদ বাংলায় বুঝিয়ে দেবেন, ভুল সংশোধন করবেন এবং আপনার শেখা পাঠ মনে রেখে রিভিশন করাবেন।" />
      {status && !status.is_live && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          ⚠️ AI শিক্ষক এখন পরীক্ষামূলক মোডে চলছে (আসল AI চালু নেই)। অ্যাডমিনকে সার্ভারে ANTHROPIC_API_KEY সেট করতে হবে।
        </p>
      )}
      {usage && (
        <p className="text-sm text-muted-foreground">
          আজ বাকি আছে: <b className="text-foreground">{bnNum(usage.messages_left)}</b> / {bnNum(usage.message_limit)}টি বার্তা
          {usage.tier === "premium" ? " (প্রিমিয়াম)" : ""}
        </p>
      )}
      <Suspense><NewConversation /></Suspense>
      <section className="space-y-2">
        <h2 className="text-lg font-bold">আগের আলাপ</h2>
        {isLoading ? <LoadingState rows={2} /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : !data?.results.length ? (
          <p className="text-sm text-muted-foreground">এখনো কোনো আলাপ নেই।</p>
        ) : (
          <div className="divide-y rounded-xl border bg-card">
            {data.results.map((c) => (
              <div key={c.id} className="flex items-center gap-3 p-3">
                <Bot className="size-5 text-emerald" />
                <Link href={`/ai-teacher/${c.id}`} className="min-w-0 flex-1">
                  <p dir="auto" className="truncate font-medium">{c.title || "নতুন আলাপ"}</p>
                  <p className="text-xs text-muted-foreground">{MODES.find((m) => m.key === c.mode)?.title}{c.lesson_title_bn ? ` · ${c.lesson_title_bn}` : ""} · {new Date(c.updated_at).toLocaleDateString("bn-BD")}</p>
                </Link>
                <Button variant="ghost" size="icon-sm" aria-label="মুছুন" onClick={async () => { await del(`ai/conversations/${c.id}/`); void mutate(); }}><Trash2 /></Button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
