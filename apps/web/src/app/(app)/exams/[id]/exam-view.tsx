"use client";

import { CheckCircle2, Clock, XCircle } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { AudioButton } from "@/components/audio-button";
import { ExamRunner, type AnswerValue } from "@/components/question-runner";
import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { ArabicText, BengaliText } from "@/components/text";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { errorMessage, post, useApi } from "@/lib/api";
import { bnNum } from "@/lib/labels";
import type { Exam, ExamAttempt, ExamResult } from "@/lib/types";
import { cn } from "@/lib/utils";

const HAS_ARABIC = /[؀-ۿ]/;

function Timer({ minutes, startedAt }: { minutes: number; startedAt: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const left = Math.max(0, minutes * 60 - Math.floor((now - startedAt) / 1000));
  const mm = Math.floor(left / 60), ss = left % 60;
  return (
    <span className={cn("flex items-center gap-1 rounded-full px-3 py-1 text-sm", left < 120 ? "bg-destructive/10 text-destructive" : "bg-muted")}>
      <Clock className="size-4" /> {bnNum(mm)}:{bnNum(String(ss).padStart(2, "0"))}
    </span>
  );
}

export function ExamView({ id }: { id: string }) {
  const { data: exam, error, isLoading, mutate } = useApi<Exam>(`assessment/exams/${id}/`);
  const [attempt, setAttempt] = useState<ExamAttempt | null>(null);
  const [startedAt, setStartedAt] = useState(0);
  const [result, setResult] = useState<ExamResult | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (isLoading) return <LoadingState rows={3} />;
  if (error || !exam) return <ErrorState error={error} onRetry={() => mutate()} />;

  async function start() {
    try {
      setAttempt(await post<ExamAttempt>(`assessment/exams/${exam!.id}/start/`));
      setStartedAt(Date.now());
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  async function submit(answers: Record<number, AnswerValue>) {
    if (!attempt) return;
    setSubmitting(true);
    try {
      const payload = { answers: Object.entries(answers).map(([q, v]) => ({ question: Number(q), ...v })) };
      setResult(await post<ExamResult>(`assessment/attempts/${attempt.id}/submit/`, payload));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setSubmitting(false);
    }
  }

  if (result) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <Card className={result.passed ? "border-emerald" : "border-destructive/40"}>
          <CardContent className="space-y-2 py-6 text-center">
            <p className="text-5xl">{result.passed ? "🎉" : "💪"}</p>
            <p className="text-3xl font-bold">{bnNum(result.percent)}%</p>
            <p>{bnNum(result.score)}/{bnNum(result.max_score)} নম্বর</p>
            <p className="font-semibold">{result.message_bn}</p>
            {result.late && <p className="text-sm text-amber-600">সময়ের পরে জমা দেওয়া হয়েছে।</p>}
          </CardContent>
        </Card>
        <h2 className="text-xl font-bold">প্রতিটি প্রশ্নের ব্যাখ্যা</h2>
        {result.results.map((r, i) => (
          <Card key={r.question} size="sm" className={r.is_correct ? "border-emerald/40" : "border-destructive/30"}>
            <CardContent className="space-y-2">
              <p className="flex items-start gap-2 font-semibold">
                {r.is_correct ? <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-emerald" /> : <XCircle className="mt-0.5 size-5 shrink-0 text-destructive" />}
                <span>{bnNum(i + 1)}. {r.prompt_bn}</span>
              </p>
              {r.arabic_text && <ArabicText size="md">{r.arabic_text}</ArabicText>}
              <p className="text-sm">আপনার উত্তর: <span dir="auto" className={cn(HAS_ARABIC.test(r.your_answer) && "arabic text-lg")}>{r.your_answer || "— (উত্তর দেননি)"}</span></p>
              {!r.is_correct && (
                <div className="text-sm">
                  সঠিক উত্তর:{" "}
                  {r.correct_answers.map((a) => (
                    <span key={a} className="me-2 inline-flex items-center gap-1">
                      <span dir="auto" className={cn("font-semibold", HAS_ARABIC.test(a) && "arabic text-lg")}>{a}</span>
                      {HAS_ARABIC.test(a) && <AudioButton text={a} size="icon-sm" />}
                    </span>
                  ))}
                </div>
              )}
              <BengaliText className="text-sm whitespace-pre-line text-muted-foreground">📘 {r.explanation_bn}</BengaliText>
            </CardContent>
          </Card>
        ))}
        <div className="flex gap-2">
          <Link href="/exams" className={buttonVariants({ variant: "outline" })}>পরীক্ষার তালিকা</Link>
          <Button onClick={() => { setResult(null); setAttempt(null); }}>আবার দিন</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <PageHeader title={exam.title_bn} description={exam.description_bn}
        actions={attempt && exam.time_limit_minutes ? <Timer minutes={exam.time_limit_minutes} startedAt={startedAt} /> : undefined} />
      {!attempt ? (
        <Card>
          <CardContent className="space-y-3 py-6 text-center">
            <p>{bnNum(exam.question_count)}টি প্রশ্ন{exam.time_limit_minutes && ` · সময় ${bnNum(exam.time_limit_minutes)} মিনিট`} · পাস নম্বর {bnNum(exam.pass_percent)}%</p>
            <p className="text-sm text-muted-foreground">সব প্রশ্নের উত্তর দিয়ে শেষে জমা দিন। তারপর প্রতিটি উত্তরের ব্যাখ্যা দেখতে পাবেন।</p>
            <Button size="lg" onClick={start} className="bg-emerald text-emerald-foreground hover:bg-emerald/90">পরীক্ষা শুরু করুন</Button>
          </CardContent>
        </Card>
      ) : (
        <ExamRunner questions={exam.questions ?? []} onSubmit={submit} submitting={submitting} />
      )}
    </div>
  );
}
