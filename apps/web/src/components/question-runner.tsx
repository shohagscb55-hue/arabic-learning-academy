"use client";

import { ArrowLeft, ArrowRight, CheckCircle2, Keyboard, Loader2, RotateCcw, XCircle } from "lucide-react";
import { useEffect, useState } from "react";

import { ArabicKeyboard } from "@/components/arabic-keyboard";
import { AudioButton } from "@/components/audio-button";
import { ArabicText, BengaliText } from "@/components/text";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { errorMessage, post } from "@/lib/api";
import { speakArabic } from "@/lib/speech";
import type { GradeResult, Question } from "@/lib/types";
import { cn } from "@/lib/utils";

const HAS_ARABIC = /[؀-ۿ]/;

export type AnswerValue = { response_text?: string; answer_id?: number | null };

/** Renders the right input for a question and reports the current answer upwards. */
function AnswerInput({ q, value, onChange, disabled }: { q: Question; value: AnswerValue; onChange: (v: AnswerValue) => void; disabled?: boolean }) {
  const [showKb, setShowKb] = useState(false);
  const text = value.response_text ?? "";

  if (q.answer_mode === "choice") {
    return (
      <div className="grid gap-2 sm:grid-cols-2" role="radiogroup">
        {q.options.map((o) => {
          const selected = value.answer_id === o.id;
          const arabic = HAS_ARABIC.test(o.text);
          return (
            <button
              key={o.id}
              type="button"
              role="radio"
              aria-checked={selected}
              disabled={disabled}
              onClick={() => onChange({ answer_id: o.id })}
              className={cn(
                "min-h-14 rounded-xl border-2 px-4 py-2 text-start transition-colors disabled:opacity-80",
                selected ? "border-emerald bg-accent" : "border-border bg-card hover:border-emerald/50",
              )}
            >
              {arabic ? (
                <span dir="rtl" lang="ar" className="arabic block text-right text-2xl">{o.text}</span>
              ) : (
                <span className="bengali block text-lg">{o.text}</span>
              )}
            </button>
          );
        })}
      </div>
    );
  }

  if (q.answer_mode === "tokens") {
    const chosen = text ? text.split(" ") : [];
    const remaining = [...q.tokens];
    for (const c of chosen) {
      const i = remaining.indexOf(c);
      if (i >= 0) remaining.splice(i, 1);
    }
    return (
      <div className="space-y-3">
        <div dir="rtl" className="flex min-h-16 flex-wrap items-center gap-2 rounded-xl border-2 border-dashed bg-muted/40 p-3">
          {chosen.length === 0 && <span className="bengali text-sm text-muted-foreground" dir="ltr">নিচের শব্দগুলো ক্রম অনুযায়ী চাপুন (ডান থেকে বামে)</span>}
          {chosen.map((t, i) => (
            <button key={`${t}-${i}`} type="button" disabled={disabled} onClick={() => onChange({ response_text: chosen.filter((_, j) => j !== i).join(" ") })}
              className="arabic rounded-lg bg-primary px-3 py-1 text-xl text-primary-foreground">
              {t}
            </button>
          ))}
        </div>
        <div dir="rtl" className="flex flex-wrap gap-2">
          {remaining.map((t, i) => (
            <button key={`${t}-${i}`} type="button" disabled={disabled} onClick={() => onChange({ response_text: [...chosen, t].join(" ") })}
              className="arabic rounded-lg border-2 bg-card px-3 py-1 text-xl hover:border-emerald">
              {t}
            </button>
          ))}
        </div>
      </div>
    );
  }

  const expectsArabic = q.kind === "bn_to_ar" || q.kind === "fill_blank" || q.kind === "sentence_build";
  return (
    <div className="space-y-2">
      <Input
        dir={expectsArabic ? "rtl" : "auto"}
        lang={expectsArabic ? "ar" : "bn"}
        value={text}
        disabled={disabled}
        onChange={(e) => onChange({ response_text: e.target.value })}
        placeholder={expectsArabic ? "আরবিতে লিখুন…" : "উত্তর লিখুন…"}
        className={cn("h-14 text-xl", expectsArabic && "arabic text-2xl")}
        autoComplete="off"
      />
      {expectsArabic && !disabled && (
        <>
          <Button type="button" variant="ghost" size="sm" onClick={() => setShowKb((s) => !s)}>
            <Keyboard /> {showKb ? "কিবোর্ড লুকান" : "আরবি কিবোর্ড"}
          </Button>
          {showKb && (
            <ArabicKeyboard onKey={(k) => onChange({ response_text: text + k })} onBackspace={() => onChange({ response_text: text.slice(0, -1) })} />
          )}
          <p className="text-xs text-muted-foreground">হরকত (যবর/যের/পেশ) ছাড়া লিখলেও চলবে।</p>
        </>
      )}
    </div>
  );
}

function QuestionHeader({ q, autoPlay }: { q: Question; autoPlay?: boolean }) {
  useEffect(() => {
    if (autoPlay && q.kind === "listening" && q.audio_text) void speakArabic(q.audio_text);
  }, [q.id, autoPlay, q.kind, q.audio_text]);

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs text-muted-foreground">{q.kind_label}</span>
      </div>
      <BengaliText className="text-lg font-semibold">{q.prompt_bn}</BengaliText>
      {(q.arabic_text || q.audio_text) && (
        <div className="flex items-center justify-end gap-3 rounded-xl bg-muted/50 p-4">
          {q.audio_text && <AudioButton text={q.audio_text} size={q.kind === "listening" ? "default" : "icon"} label="আবার শুনুন" />}
          {q.arabic_text && q.kind !== "listening" && <ArabicText size="lg">{q.arabic_text}</ArabicText>}
        </div>
      )}
    </div>
  );
}

function Feedback({ r }: { r: GradeResult }) {
  return (
    <div role="status" className={cn("space-y-2 rounded-xl border-2 p-4", r.is_correct ? "border-emerald bg-accent" : "border-destructive/40 bg-destructive/5")}>
      <p className="flex items-center gap-2 font-semibold">
        {r.is_correct ? <CheckCircle2 className="text-emerald" /> : <XCircle className="text-destructive" />}
        <span className="bengali">{r.feedback_bn}</span>
      </p>
      {!r.is_correct && r.correct_answers.length > 0 && (
        <div>
          <p className="text-sm text-muted-foreground">সঠিক উত্তর:</p>
          {r.correct_answers.map((a) =>
            HAS_ARABIC.test(a) ? (
              <div key={a} className="flex items-center justify-end gap-2">
                <AudioButton text={a} size="icon-sm" />
                <ArabicText size="md">{a}</ArabicText>
              </div>
            ) : (
              <BengaliText key={a} className="font-semibold">{a}</BengaliText>
            ),
          )}
        </div>
      )}
      <BengaliText className="text-sm whitespace-pre-line">📘 {r.explanation_bn}</BengaliText>
    </div>
  );
}

const hasAnswer = (v?: AnswerValue) => !!v && (v.answer_id != null || !!v.response_text?.trim());

/** Practice: one question at a time, graded instantly by the server with Bengali feedback. */
export function PracticeRunner({ questions, onComplete }: { questions: Question[]; onComplete?: () => Promise<void> | void }) {
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState<AnswerValue>({});
  const [result, setResult] = useState<GradeResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [correct, setCorrect] = useState(0);
  const [done, setDone] = useState(false);
  const q = questions[index];

  async function check() {
    setBusy(true);
    setError(null);
    try {
      const r = await post<GradeResult>(`assessment/questions/${q.id}/check/`, answer);
      setResult(r);
      if (r.is_correct) setCorrect((c) => c + 1);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function next() {
    if (index + 1 < questions.length) {
      setIndex(index + 1);
      setAnswer({});
      setResult(null);
    } else {
      setBusy(true);
      try {
        await onComplete?.();
      } finally {
        setBusy(false);
        setDone(true);
      }
    }
  }

  function retry() {
    setAnswer({});
    setResult(null);
  }

  if (done) {
    return (
      <Card>
        <CardContent className="space-y-3 text-center">
          <p className="text-4xl">{correct / questions.length >= 0.7 ? "🎉" : "💪"}</p>
          <p className="text-xl font-bold">{questions.length}টির মধ্যে {correct}টি সঠিক</p>
          <Button onClick={() => { setIndex(0); setCorrect(0); setDone(false); retry(); }} variant="outline">
            <RotateCcw /> আবার অনুশীলন করুন
          </Button>
        </CardContent>
      </Card>
    );
  }
  if (!q) return null;

  return (
    <Card>
      <CardContent className="space-y-5">
        <div className="flex items-center gap-3">
          <Progress value={(index / questions.length) * 100} className="flex-1" aria-label="অগ্রগতি" />
          <span className="text-sm text-muted-foreground">{index + 1}/{questions.length}</span>
        </div>
        <QuestionHeader q={q} autoPlay />
        <AnswerInput q={q} value={answer} onChange={setAnswer} disabled={!!result} />
        {error && <p className="text-sm text-destructive">{error}</p>}
        {result && <Feedback r={result} />}
        <div className="flex flex-wrap justify-end gap-2">
          {result && !result.is_correct && (
            <Button variant="outline" onClick={retry}>
              <RotateCcw /> আবার চেষ্টা
            </Button>
          )}
          {!result ? (
            <Button onClick={check} disabled={busy || !hasAnswer(answer)} className="min-w-32 bg-emerald text-emerald-foreground hover:bg-emerald/90">
              {busy && <Loader2 className="animate-spin" />} উত্তর যাচাই করুন
            </Button>
          ) : (
            <Button onClick={next} disabled={busy} className="min-w-32">
              {busy && <Loader2 className="animate-spin" />}
              {index + 1 < questions.length ? "পরের প্রশ্ন" : "শেষ করুন"} <ArrowLeft className="rotate-180" />
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

/** Exam: answers collected locally, graded together on submit. */
export function ExamRunner({ questions, onSubmit, submitting }: { questions: Question[]; onSubmit: (answers: Record<number, AnswerValue>) => void; submitting?: boolean }) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, AnswerValue>>({});
  const q = questions[index];
  const answered = questions.filter((x) => hasAnswer(answers[x.id])).length;

  return (
    <Card>
      <CardContent className="space-y-5">
        <div className="flex items-center gap-3">
          <Progress value={(answered / questions.length) * 100} className="flex-1" aria-label="উত্তর দেওয়া হয়েছে" />
          <span className="text-sm text-muted-foreground">প্রশ্ন {index + 1}/{questions.length}</span>
        </div>
        <QuestionHeader q={q} />
        <AnswerInput q={q} value={answers[q.id] ?? {}} onChange={(v) => setAnswers((a) => ({ ...a, [q.id]: v }))} />
        <div className="flex flex-wrap gap-1.5" aria-label="প্রশ্নসমূহ">
          {questions.map((x, i) => (
            <button key={x.id} type="button" onClick={() => setIndex(i)} aria-label={`প্রশ্ন ${i + 1}`}
              className={cn("size-8 rounded-md border text-sm", i === index && "ring-2 ring-emerald", hasAnswer(answers[x.id]) ? "bg-primary text-primary-foreground" : "bg-card")}>
              {i + 1}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap justify-between gap-2">
          <Button variant="outline" onClick={() => setIndex((i) => i - 1)} disabled={index === 0}>
            <ArrowRight className="rotate-180" /> আগের
          </Button>
          {index + 1 < questions.length ? (
            <Button onClick={() => setIndex((i) => i + 1)}>
              পরের <ArrowLeft className="rotate-180" />
            </Button>
          ) : (
            <Button onClick={() => onSubmit(answers)} disabled={submitting} className="bg-emerald text-emerald-foreground hover:bg-emerald/90">
              {submitting && <Loader2 className="animate-spin" />} জমা দিন ({answered}/{questions.length})
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
