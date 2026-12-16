"use client";

import { GraduationCap, Play, RotateCcw, Square, Timer } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { TypingKeyboard } from "@/components/typing-keyboard";
import { TypingStats } from "@/components/typing-stats";
import { DifficultLetters } from "@/components/typing-progress";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage, post, useApi } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { bnNum } from "@/lib/labels";
import { LetterAudio } from "@/lib/letter-audio";
import {
  buildTestText, classify, compareUnits, isCharacterKey, keyForChar, lessonUnits, lessonWords, mapPhysicalKey,
  newMistakes, tallyLetters, testItems, testScore, type LetterTally,
} from "@/lib/typing";
import { cn } from "@/lib/utils";

type Lesson = components["schemas"]["TypingLesson"];
type Letter = components["schemas"]["ArabicLetter"];
type Session = components["schemas"]["TypingSession"];
type Stats = components["schemas"]["TypingStats"];
type Kind = "words" | "sentences";

const MINUTES = [1, 2, 5] as const;
const WORD_STYLE = {
  correct: "text-emerald-700 dark:text-emerald-400",
  wrong: "text-red-600 underline decoration-wavy dark:text-red-400",
  current: "rounded bg-amber-100 px-1 dark:bg-amber-900/50",
  pending: "text-muted-foreground",
} as const;

const clock = (s: number) => `${bnNum(Math.floor(s / 60))}:${bnNum(String(Math.max(0, s) % 60).padStart(2, "0"))}`;

/** Timed typing test: 1, 2 or 5 minutes of shuffled words or sentences; results are saved and listed. */
export default function TypingTestPage() {
  const { data: lessons, error, isLoading, mutate: reload } = useApi<Lesson[]>("typing/lessons/");
  const { data: letters } = useApi<Letter[]>("typing/letters/");
  const { data: stats, mutate: reloadStats } = useApi<Stats>("typing/stats/");
  const [minutes, setMinutes] = useState<number>(1);
  const [kind, setKind] = useState<Kind>("words");
  const [text, setText] = useState<string | null>(null); // null = not started
  const [raw, setRaw] = useState("");
  const [typed, setTyped] = useState("");
  const [mistakes, setMistakes] = useState(0);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(0);
  const [ended, setEnded] = useState(false);
  const [result, setResult] = useState<Session | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [letterSound, setLetterSound] = useState(true);
  const [mapEnglish, setMapEnglish] = useState(false);
  const [pressed, setPressed] = useState<string | null>(null);
  const [shiftHeld, setShiftHeld] = useState(false);
  const [audio] = useState(() => new LetterAudio());
  const box = useRef<HTMLTextAreaElement>(null);
  const prevRaw = useRef("");
  const startedIso = useRef<string | null>(null);
  const finishing = useRef(false);
  const tally = useRef<Record<string, LetterTally>>({}); // which letters went wrong, sent with the result

  const items = useMemo(() => testItems(lessons ?? [], kind), [lessons, kind]);
  const target = useMemo(() => lessonUnits(text ?? "", false), [text]);
  const byChar = useMemo(() => new Map((letters ?? []).map((l) => [l.character, l])), [letters]);

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("typing-settings") || "{}");
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read once after mount (localStorage is client-only)
      setLetterSound(saved.letterSound !== "off");
      setMapEnglish(!!saved.mapEnglish);
    } catch {
      /* ignore broken settings */
    }
  }, []);
  useEffect(() => {
    if (!letters) return;
    void audio.preload(letters.map((l) => l.audio_url).filter((u): u is string => !!u));
  }, [letters, audio]);
  useEffect(() => () => audio.stop(), [audio]);

  const save = useCallback(async (seconds: number, correct: number, total: number, errors: number) => {
    setSaveError(null);
    try {
      const saved = await post<Session>("typing/sessions/", {
        mode: "test", test_minutes: minutes, started_at: startedIso.current, duration_seconds: Math.max(1, seconds),
        total_characters: total, correct_characters: correct, incorrect_characters: errors, finished: true,
        letters: tally.current,
      });
      setResult(saved);
      void reloadStats();
    } catch (e) {
      setSaveError(errorMessage(e));
    }
  }, [minutes, reloadStats]);

  const [pending, setPending] = useState<[number, number, number, number] | null>(null);

  const finish = useCallback((at: number) => {
    if (finishing.current || !startedAt) return;
    finishing.current = true;
    setEnded(true);
    audio.stop();
    const seconds = Math.min(minutes * 60, Math.round((at - startedAt) / 1000));
    const score = testScore(target, typed);
    const args: [number, number, number, number] = [seconds, score.correct, score.typed, mistakes];
    setPending(args);
    if (score.typed === 0) return; // nothing typed: nothing to save
    void save(...args);
  }, [startedAt, minutes, target, typed, mistakes, audio, save]);

  // Countdown: runs from the first key press; the test ends by itself when the time is up.
  useEffect(() => {
    if (!startedAt || ended) return;
    const t = setInterval(() => {
      const at = Date.now();
      setNow(at);
      if (at - startedAt >= minutes * 60_000) finish(at);
    }, 250);
    return () => clearInterval(t);
  }, [startedAt, ended, minutes, finish]);

  const start = () => {
    setText(buildTestText(items, minutes * 60 * 8)); // more text than anyone can type in the time
    setRaw("");
    setTyped("");
    prevRaw.current = "";
    setMistakes(0);
    setStartedAt(null);
    setEnded(false);
    setResult(null);
    setSaveError(null);
    setPending(null);
    finishing.current = false;
    tally.current = {};
    startedIso.current = null;
    requestAnimationFrame(() => box.current?.focus());
  };

  const update = useCallback((value: string) => {
    if (ended || text === null) return;
    const ev = classify(prevRaw.current, value);
    prevRaw.current = value;
    setRaw(value);
    const units = lessonUnits(value, false, true);
    setMistakes((m) => m + newMistakes(target, typed, units));
    tallyLetters(tally.current, target, typed, units);
    setTyped(units);
    if (!startedAt && units) {
      const at = Date.now();
      setStartedAt(at);
      setNow(at);
      startedIso.current = new Date(at).toISOString();
    }
    if (ev.type === "letter" && letterSound) {
      const url = byChar.get(ev.char)?.audio_url;
      if (url) audio.play(url);
    }
  }, [ended, text, target, typed, startedAt, letterSound, byChar, audio]);

  const insert = useCallback((chars: string) => {
    const el = box.current;
    const s = el?.selectionStart ?? prevRaw.current.length;
    const e = el?.selectionEnd ?? s;
    update(prevRaw.current.slice(0, s) + chars + prevRaw.current.slice(e));
    const caret = s + chars.length;
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(caret, caret);
    });
  }, [update]);

  const backspace = useCallback(() => {
    const el = box.current;
    const s = el?.selectionStart ?? prevRaw.current.length;
    const e = el?.selectionEnd ?? s;
    const from = s === e ? Math.max(0, s - 1) : s;
    update(prevRaw.current.slice(0, from) + prevRaw.current.slice(e));
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(from, from);
    });
  }, [update]);

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    audio.unlock();
    if (e.key === "Shift") setShiftHeld(true);
    setPressed(e.code);
    if (!mapEnglish || !isCharacterKey(e) || /[؀-ۿ]/.test(e.key)) return;
    const mapped = mapPhysicalKey(e.code, e.shiftKey);
    if (mapped) {
      e.preventDefault();
      insert(mapped);
    }
  }

  if (isLoading) return <LoadingState />;
  if (error || !lessons) return <ErrorState error={error} onRetry={() => reload()} />;

  const running = text !== null && !ended;
  const left = startedAt ? Math.max(0, Math.ceil((startedAt + minutes * 60_000 - now) / 1000)) : minutes * 60;
  const states = compareUnits(target, typed);
  const hasError = states.slice(0, typed.length).includes("wrong");
  const nextChar = !hasError && typed.length < target.length ? target[typed.length] : null;
  const hint = nextChar === " " ? { code: "Space", shift: false } : nextChar ? keyForChar(nextChar) : null;
  const correctSoFar = states.filter((s) => s === "correct").length;
  const elapsedMin = startedAt ? Math.max(1000, now - startedAt) / 60000 : 0;
  const liveWpm = startedAt ? correctSoFar / 5 / elapsedMin : 0;

  // Show a window of words around the current one, so a long test text stays readable.
  const words = text ? lessonWords(text, false, typed) : [];
  let here = words.findIndex((w) => w.state === "current");
  if (here < 0) here = Math.max(0, words.findLastIndex((w) => w.state !== "pending"));
  const from = Math.max(0, here - 4);
  const shown = words.slice(from, from + 24);

  return (
    <div className="space-y-4">
      <PageHeader
        title="টাইপিং টেস্ট"
        titleAr="اِخْتِبَارُ الْكِتَابَةِ"
        description="নির্দিষ্ট সময়ে কত দ্রুত আর কত নির্ভুলভাবে আরবি টাইপ করতে পারেন, মেপে দেখুন।"
        actions={<Link href="/typing/lessons" className={buttonVariants({ variant: "outline" })}><GraduationCap /> টাইপিং পাঠ</Link>}
      />

      {!running && (
        <Card>
          <CardContent className="bengali space-y-4 pt-6">
            <div className="flex flex-wrap items-center gap-2">
              <span className="w-20 text-sm text-muted-foreground">সময়:</span>
              {MINUTES.map((m) => (
                <Button key={m} type="button" size="sm" variant={minutes === m ? "default" : "outline"} onClick={() => setMinutes(m)}>
                  {bnNum(m)} মিনিট
                </Button>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="w-20 text-sm text-muted-foreground">লেখা:</span>
              <Button type="button" size="sm" variant={kind === "words" ? "default" : "outline"} onClick={() => setKind("words")}>
                শব্দ
              </Button>
              <Button type="button" size="sm" variant={kind === "sentences" ? "default" : "outline"} onClick={() => setKind("sentences")}>
                কথা ও বাক্য
              </Button>
            </div>
            <p className="text-sm text-muted-foreground">
              টাইপিং পাঠের শব্দ আর বাক্য এলোমেলো করে দেওয়া হবে। প্রথম অক্ষর চাপলেই ঘড়ি চলবে। হরকত আর বিরামচিহ্ন না দিলেও চলবে।
            </p>
            <Button type="button" onClick={start} disabled={!items.length}><Play /> {result || pending ? "আবার টেস্ট দিন" : "টেস্ট শুরু করুন"}</Button>
          </CardContent>
        </Card>
      )}

      {ended && pending && (
        <Card className="border-emerald-300 dark:border-emerald-800">
          <CardHeader><CardTitle className="bengali">টেস্টের ফল ({bnNum(minutes)} মিনিট)</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {result ? (
              <TypingStats wpm={Number(result.words_per_minute)} cpm={Number(result.characters_per_minute)}
                           accuracy={Number(result.accuracy)} seconds={result.duration_seconds} mistakes={result.incorrect_characters} />
            ) : pending[2] === 0 ? (
              <p className="bengali text-sm text-muted-foreground">কিছু টাইপ করা হয়নি, তাই ফল সংরক্ষণ হয়নি।</p>
            ) : saveError ? (
              <p className="bengali text-sm text-red-600">
                ফল সংরক্ষণ হয়নি: {saveError}{" "}
                <Button type="button" size="sm" variant="outline" onClick={() => void save(...pending)}>আবার চেষ্টা</Button>
              </p>
            ) : (
              <p className="bengali text-sm text-muted-foreground">ফল সংরক্ষণ হচ্ছে…</p>
            )}
          </CardContent>
        </Card>
      )}

      {running && (
        <Card>
          <CardContent className="space-y-3 pt-6">
            <div className="bengali flex flex-wrap items-center gap-x-4 gap-y-1">
              <span className={cn("flex items-center gap-1 text-2xl font-bold tabular-nums", left <= 10 && startedAt && "text-red-600")}>
                <Timer className="size-6" /> {clock(left)}
              </span>
              {startedAt ? (
                <span className="text-sm text-muted-foreground">
                  এখন: {bnNum(liveWpm.toFixed(0))} শব্দ/মিনিট · ভুল {bnNum(mistakes)}
                </span>
              ) : (
                <span className="text-sm text-muted-foreground">প্রথম অক্ষর চাপলেই ঘড়ি চলবে।</span>
              )}
              {hasError && <span className="text-sm font-medium text-red-600">ভুল অক্ষর — Backspace দিয়ে ঠিক করুন।</span>}
              <Button type="button" size="sm" variant="outline" className="ms-auto" disabled={!startedAt}
                      onClick={() => finish(Date.now())}>
                <Square /> এখনই শেষ করুন
              </Button>
            </div>
            <p lang="ar" dir="rtl" className="arabic min-h-28 text-3xl leading-loose" aria-label="যা টাইপ করবেন">
              {shown.map((w, i) => (
                <span key={from + i}>
                  <span className={WORD_STYLE[w.state]}>{w.text}</span>{" "}
                </span>
              ))}
            </p>
            <Textarea
              ref={box}
              dir="rtl"
              lang="ar"
              value={raw}
              spellCheck={false}
              autoComplete="off"
              autoCorrect="off"
              rows={2}
              placeholder="এখানে টাইপ করুন…"
              className="arabic text-2xl leading-loose"
              onChange={(e) => update(e.target.value)}
              onKeyDown={onKeyDown}
              onKeyUp={(e) => { if (e.key === "Shift") setShiftHeld(false); setPressed(null); }}
              onPaste={(e) => e.preventDefault()}
            />
            <div className="bengali flex flex-wrap items-center gap-4 text-sm">
              <label className="flex items-center gap-2">
                <Switch checked={letterSound} onCheckedChange={setLetterSound} /> অক্ষরের নাম শোনান
              </label>
              <label className="flex items-center gap-2">
                <Switch checked={mapEnglish} onCheckedChange={setMapEnglish} /> ইংরেজি কিবোর্ডে আরবি
              </label>
              <Button type="button" size="sm" variant="ghost" onClick={start}><RotateCcw /> নতুন করে শুরু</Button>
            </div>
            <TypingKeyboard
              pressed={pressed}
              hint={hint}
              shiftHeld={shiftHeld}
              onKey={(chars, code) => { audio.unlock(); setPressed(code); insert(chars); }}
              onBackspace={backspace}
              onEnter={() => insert(" ")}
            />
          </CardContent>
        </Card>
      )}

      {stats && <History stats={stats} />}
    </div>
  );
}

function History({ stats }: { stats: Stats }) {
  const n = (v: string | null | undefined, digits = 1) => (v == null ? "—" : bnNum(Number(v).toFixed(digits)));
  const tiles = [
    [n(stats.best_test_wpm), "সেরা গতি (শব্দ/মিনিট)"],
    [`${n(stats.best_test_accuracy)}%`, "সেরা নির্ভুলতা"],
    [n(stats.recent_test_wpm), "শেষ ১০ টেস্টের গড় গতি"],
    [bnNum(stats.tests_taken), "মোট টেস্ট"],
  ];
  return (
    <Card>
      <CardHeader><CardTitle className="bengali">আপনার টেস্টের হিসাব</CardTitle></CardHeader>
      <CardContent className="bengali space-y-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {tiles.map(([v, label]) => (
            <div key={label} className="rounded-lg border p-3 text-center">
              <p className="text-2xl font-bold">{v}</p>
              <p className="text-xs text-muted-foreground">{label}</p>
            </div>
          ))}
        </div>
        <DifficultLetters letters={stats.difficult_letters} />
        <p className="text-xs text-muted-foreground">গতি = প্রতি মিনিটে সঠিক অক্ষর ÷ ৫ (৫টি অক্ষর = ১ শব্দ)। নির্ভুলতা = সঠিক ÷ (সঠিক + ভুল চাপ)।</p>
        {stats.recent_tests.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-muted-foreground">
                <tr className="border-b text-start">
                  <th className="py-2 text-start font-normal">তারিখ</th>
                  <th className="py-2 text-start font-normal">সময়</th>
                  <th className="py-2 text-start font-normal">শব্দ/মিনিট</th>
                  <th className="py-2 text-start font-normal">নির্ভুলতা</th>
                  <th className="py-2 text-start font-normal">ভুল</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_tests.map((t) => (
                  <tr key={t.id} className="border-b last:border-0">
                    <td className="py-2">{bnNum(new Date(t.completed_at).toLocaleDateString("en-GB"))}</td>
                    <td className="py-2">{bnNum(t.test_minutes ?? 0)} মিনিট</td>
                    <td className="py-2 font-medium">{n(t.words_per_minute)}</td>
                    <td className="py-2">{n(t.accuracy)}%</td>
                    <td className="py-2">{bnNum(t.incorrect_characters)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">এখনো কোনো টেস্ট দেননি।</p>
        )}
      </CardContent>
    </Card>
  );
}
