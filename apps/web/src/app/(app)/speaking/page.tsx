"use client";

import { ArrowLeft, Circle, Play, Square } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { AudioButton } from "@/components/audio-button";
import { SpeakCheck } from "@/components/speak-check";
import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { ArabicText, BengaliText, RegisterBadge } from "@/components/text";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { post, useApi, type Paginated } from "@/lib/api";
import { bnNum, topicBn } from "@/lib/labels";
import { recordingSupported, startRecording } from "@/lib/speech";
import { useMounted } from "@/lib/use-mounted";
import type { Expression } from "@/lib/types";
import { cn } from "@/lib/utils";

const SITUATIONS = ["greetings", "introduction", "shopping", "transport", "workplace", "emergency"];

/** Record yourself, then play your voice and the model pronunciation one after another. */
function Recorder({ target }: { target: string }) {
  const mounted = useMounted();
  const [rec, setRec] = useState<{ stop: () => Promise<Blob> } | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const started = useRef(0);

  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  if (!mounted || !recordingSupported()) return null;

  async function toggle() {
    if (rec) {
      const blob = await rec.stop();
      setRec(null);
      setUrl(URL.createObjectURL(blob));
      const minutes = Math.min(2, Math.max(0.25, (Date.now() - started.current) / 60000));
      void post("progress/activity/", { category: "speaking", minutes }).catch(() => undefined);
    } else {
      try {
        setRec(await startRecording());
        started.current = Date.now();
      } catch {
        toast.error("মাইক্রোফোন চালু করা যায়নি। ব্রাউজারে অনুমতি দিন।");
      }
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant={rec ? "destructive" : "outline"} onClick={toggle}>
        {rec ? <Square /> : <Circle className="fill-destructive text-destructive" />}
        {rec ? "রেকর্ডিং থামান" : "নিজের কণ্ঠ রেকর্ড করুন"}
      </Button>
      {url && (
        <>
          <audio src={url} controls className="h-9" />
          <AudioButton text={target} size="sm" label="মূল উচ্চারণ" />
        </>
      )}
    </div>
  );
}

export default function SpeakingPage() {
  const [situation, setSituation] = useState("greetings");
  const [i, setI] = useState(0);
  const { data, error, isLoading, mutate } = useApi<Paginated<Expression>>(`curriculum/expressions/?situation=${situation}&page_size=100`);
  const items = data?.results ?? [];
  const e = items[i % Math.max(items.length, 1)];

  return (
    <div className="space-y-5">
      <PageHeader titleAr="المُحَادَثَة" title="বলার অনুশীলন" description="বাক্যটি শুনুন, তারপর 🎤 চেপে জোরে বলুন। ব্রাউজার আপনার কথা চিনে মিলিয়ে দেখবে। নিজের কণ্ঠ রেকর্ড করে মূল উচ্চারণের সাথে তুলনাও করতে পারবেন।" />
      <div className="flex flex-wrap gap-1.5">
        {SITUATIONS.map((s) => (
          <button key={s} onClick={() => { setSituation(s); setI(0); }}
            className={cn("rounded-full border px-3 py-1 text-sm", situation === s ? "border-emerald bg-emerald text-emerald-foreground" : "bg-card hover:bg-muted")}>
            {topicBn(s)}
          </button>
        ))}
      </div>

      {isLoading ? <LoadingState rows={2} /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : e && (
        <Card className="mx-auto max-w-2xl">
          <CardContent className="space-y-5 py-6">
            <div className="flex items-center justify-between text-sm text-muted-foreground">
              <span>{bnNum((i % items.length) + 1)}/{bnNum(items.length)}</span>
              <RegisterBadge register={e.register} />
            </div>
            <div className="flex items-center justify-center gap-3">
              <AudioButton text={e.arabic} audio={e.audio} />
              <ArabicText size="xl" className="text-center">{e.arabic}</ArabicText>
            </div>
            <div className="text-center">
              <BengaliText className="text-muted-foreground">উচ্চারণ: <b className="text-foreground">{e.pronunciation_bn}</b></BengaliText>
              <BengaliText className="text-lg font-semibold">{e.meaning_bn}</BengaliText>
            </div>
            <div className="flex flex-col items-center gap-4">
              <SpeakCheck key={e.id} target={e.arabic} />
              <Recorder key={`r-${e.id}`} target={e.arabic} />
            </div>
            <div className="flex justify-between">
              <Button variant="outline" onClick={() => setI((x) => (x - 1 + items.length) % items.length)}>আগের</Button>
              <Button onClick={() => setI((x) => x + 1)}>পরের বাক্য</Button>
            </div>
          </CardContent>
        </Card>
      )}

      <Card className="mx-auto max-w-2xl">
        <CardHeader><CardTitle className="text-lg">কথোপকথন অনুশীলন</CardTitle></CardHeader>
        <CardContent className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">AI শিক্ষকের সাথে ট্যাক্সি, দোকান বা অফিসের পরিস্থিতিতে কথা বলুন — মাইক্রোফোন দিয়েও উত্তর দিতে পারবেন।</p>
          <Link href="/ai-teacher?mode=roleplay" className={buttonVariants()}>
            <Play /> রোল-প্লে শুরু <ArrowLeft className="rotate-180" />
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
