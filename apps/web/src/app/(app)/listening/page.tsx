"use client";

import { CheckCircle2, Headphones, Keyboard, XCircle } from "lucide-react";
import { useCallback, useMemo, useRef, useState } from "react";

import { ArabicKeyboard } from "@/components/arabic-keyboard";
import { AudioButton } from "@/components/audio-button";
import { usePrefs } from "@/components/providers";
import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { ArabicText, BengaliText } from "@/components/text";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { post, useApi, type Paginated } from "@/lib/api";
import { bnNum } from "@/lib/labels";
import { normalizeArabic, speakArabic } from "@/lib/speech";
import type { Expression, Vocabulary } from "@/lib/types";
import { cn } from "@/lib/utils";

type Item = { arabic: string; pron: string; meaning: string };
type Mode = "meaning" | "dictation";
const SOURCES = [
  { key: "words", label: "শব্দ", path: "curriculum/vocabulary/?page_size=200" },
  { key: "saudi", label: "সৌদি বাক্য", path: "curriculum/expressions/?page_size=200" },
] as const;

function shuffle<T>(a: T[]) {
  const b = [...a];
  for (let i = b.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [b[i], b[j]] = [b[j], b[i]];
  }
  return b;
}

/** Listening drills generated from the learner's vocabulary and Saudi phrases (browser TTS). */
export default function ListeningPage() {
  const [source, setSource] = useState<(typeof SOURCES)[number]["key"]>("words");
  const [mode, setMode] = useState<Mode>("meaning");
  const path = SOURCES.find((s) => s.key === source)!.path;
  const { data, error, isLoading, mutate } = useApi<Paginated<Vocabulary | Expression>>(path);
  const { speechRate } = usePrefs();

  const items: Item[] = useMemo(
    () =>
      (data?.results ?? [])
        .filter((x) => !("part_of_speech" in x) || x.part_of_speech !== "letter")
        .map((x) => ({ arabic: x.arabic, pron: x.pronunciation_bn, meaning: x.meaning_bn })),
    [data],
  );

  const [round, setRound] = useState<{ target: Item; options: Item[] } | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const [checked, setChecked] = useState<boolean | null>(null);
  const [kb, setKb] = useState(false);
  const [score, setScore] = useState({ right: 0, total: 0 });
  const startedAt = useRef(0);

  const newRound = useCallback(() => {
    if (items.length < 4) return;
    const target = items[Math.floor(Math.random() * items.length)];
    const others = shuffle(items.filter((i) => i.meaning !== target.meaning)).slice(0, 3);
    setRound({ target, options: shuffle([target, ...others]) });
    setPicked(null);
    setTyped("");
    setChecked(null);
    startedAt.current = Date.now();
    void speakArabic(target.arabic, speechRate);
  }, [items, speechRate]);

  function reset() {
    setRound(null);
    setScore({ right: 0, total: 0 });
  }

  function record(correct: boolean) {
    setChecked(correct);
    setScore((s) => ({ right: s.right + (correct ? 1 : 0), total: s.total + 1 }));
    const minutes = Math.min(2, Math.max(0.25, (Date.now() - startedAt.current) / 60000));
    void post("progress/activity/", { category: "listening", minutes }).catch(() => undefined);
  }

  return (
    <div className="space-y-5">
      <PageHeader titleAr="الاِسْتِمَاع" title="শোনার অনুশীলন" description="শুনুন, তারপর অর্থ বেছে নিন বা যা শুনলেন তা আরবিতে লিখুন। কান অভ্যস্ত হলে সৌদিদের কথা বোঝা সহজ হবে।" />
      <div className="flex flex-wrap gap-2">
        {SOURCES.map((s) => (
          <Button key={s.key} variant={source === s.key ? "default" : "outline"} onClick={() => { setSource(s.key); reset(); }}>{s.label}</Button>
        ))}
        <span className="mx-1 w-px bg-border" />
        <Button variant={mode === "meaning" ? "default" : "outline"} onClick={() => { setMode("meaning"); reset(); }}>অর্থ বেছে নিন</Button>
        <Button variant={mode === "dictation" ? "default" : "outline"} onClick={() => { setMode("dictation"); reset(); }}>শুনে লিখুন</Button>
      </div>

      {isLoading ? <LoadingState rows={2} /> : error ? <ErrorState error={error} onRetry={() => mutate()} /> : (
        <Card className="mx-auto max-w-2xl">
          <CardContent className="space-y-5 py-6">
            <p className="text-center text-sm text-muted-foreground">স্কোর: {bnNum(score.right)}/{bnNum(score.total)}</p>
            {!round ? (
              <div className="text-center">
                <Button size="lg" onClick={newRound} className="bg-emerald text-emerald-foreground hover:bg-emerald/90"><Headphones /> শুরু করুন</Button>
              </div>
            ) : (
              <>
                <div className="flex justify-center gap-2">
                  <AudioButton text={round.target.arabic} size="default" label="আবার শুনুন" />
                  <AudioButton text={round.target.arabic} size="default" label="ধীরে শুনুন" slow />
                </div>
                {mode === "meaning" ? (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {round.options.map((o) => {
                      const isRight = o.meaning === round.target.meaning;
                      return (
                        <button key={o.meaning} disabled={checked !== null}
                          onClick={() => { setPicked(o.meaning); record(isRight); }}
                          className={cn("bengali min-h-14 rounded-xl border-2 px-4 text-lg",
                            checked !== null && isRight && "border-emerald bg-accent",
                            checked === false && picked === o.meaning && "border-destructive bg-destructive/5",
                            checked === null && "hover:border-emerald/50")}>
                          {o.meaning}
                        </button>
                      );
                    })}
                  </div>
                ) : (
                  <div className="space-y-2">
                    <Input dir="rtl" lang="ar" value={typed} onChange={(e) => setTyped(e.target.value)} disabled={checked !== null}
                      placeholder="যা শুনলেন আরবিতে লিখুন" className="arabic h-14 text-2xl" />
                    <div className="flex gap-2">
                      <Button variant="ghost" size="sm" onClick={() => setKb((k) => !k)}><Keyboard /> আরবি কিবোর্ড</Button>
                      <Button disabled={!typed.trim() || checked !== null}
                        onClick={() => record(normalizeArabic(typed) === normalizeArabic(round.target.arabic))}>যাচাই করুন</Button>
                    </div>
                    {kb && checked === null && <ArabicKeyboard onKey={(k) => setTyped((t) => t + k)} onBackspace={() => setTyped((t) => t.slice(0, -1))} />}
                  </div>
                )}
                {checked !== null && (
                  <div className={cn("space-y-1 rounded-xl border-2 p-4", checked ? "border-emerald bg-accent" : "border-destructive/40 bg-destructive/5")}>
                    <p className="flex items-center gap-2 font-semibold">
                      {checked ? <CheckCircle2 className="text-emerald" /> : <XCircle className="text-destructive" />}
                      {checked ? "সঠিক! খুব ভালো।" : "সঠিক হয়নি। সঠিক উত্তরটি দেখুন:"}
                    </p>
                    <ArabicText size="md">{round.target.arabic}</ArabicText>
                    <BengaliText className="text-sm">উচ্চারণ: {round.target.pron} — অর্থ: {round.target.meaning}</BengaliText>
                  </div>
                )}
                {checked !== null && <div className="text-center"><Button onClick={newRound}>পরেরটি শুনুন</Button></div>}
              </>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
