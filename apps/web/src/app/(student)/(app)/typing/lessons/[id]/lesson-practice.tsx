"use client";

import { ArrowLeft, ArrowRight, RotateCcw, Volume2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { TypingKeyboard } from "@/components/typing-keyboard";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { backendFileUrl, errorMessage, post, useApi } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { bnNum } from "@/lib/labels";
import { LetterAudio } from "@/lib/letter-audio";
import {
  classify, compareUnits, isCharacterKey, keyForChar, lessonUnits, lessonWords, mapPhysicalKey, newMistakes,
} from "@/lib/typing";
import { cn } from "@/lib/utils";

type Lesson = components["schemas"]["TypingLesson"];
type Letter = components["schemas"]["ArabicLetter"];
type Session = components["schemas"]["TypingSession"];

const WORD_STYLE = {
  correct: "text-emerald-700 dark:text-emerald-400",
  wrong: "text-red-600 underline decoration-wavy dark:text-red-400",
  current: "rounded bg-amber-100 px-1 dark:bg-amber-900/50",
  pending: "text-muted-foreground",
} as const;

/** Letter-sound settings are shared with the free typing page (read only here). */
function useLetterSoundSetting() {
  const [s, setS] = useState({ letterSound: "name", volume: 0.9, mapEnglish: false });
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("typing-settings") || "{}");
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read once after mount (localStorage is client-only)
      setS((old) => ({ ...old, ...saved }));
    } catch {
      /* ignore broken settings */
    }
  }, []);
  return [s, setS] as const;
}

/** One typing lesson: type the target text; speed and accuracy are saved when it is finished. */
export function LessonPractice({ id }: { id: string }) {
  const { data: lesson, error, isLoading, mutate } = useApi<Lesson>(`typing/lessons/${id}/`);
  const { data: all } = useApi<Lesson[]>("typing/lessons/");
  const { data: letters } = useApi<Letter[]>("typing/letters/");
  const [settings, setSettings] = useLetterSoundSetting();
  const [audio] = useState(() => new LetterAudio());
  const [typed, setTyped] = useState(""); // what was typed, as units (see lessonUnits)
  const [raw, setRaw] = useState("");
  const [mistakes, setMistakes] = useState(0);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(0);
  const [result, setResult] = useState<Session | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [pressed, setPressed] = useState<string | null>(null);
  const [shiftHeld, setShiftHeld] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const prevRaw = useRef("");
  const startedIso = useRef<string | null>(null);

  const strict = lesson?.strict ?? false;
  const target = useMemo(() => lessonUnits(lesson?.target_text ?? "", strict), [lesson, strict]);
  const byChar = useMemo(() => new Map((letters ?? []).map((l) => [l.character, l])), [letters]);
  const next = useMemo(() => {
    const ids = (all ?? []).filter((l) => l.target_text).map((l) => l.id);
    const at = ids.indexOf(Number(id));
    return at >= 0 && at < ids.length - 1 ? ids[at + 1] : null;
  }, [all, id]);

  useEffect(() => {
    if (!letters) return;
    void audio.preload(letters.map((l) => l.audio_url).filter((u): u is string => !!u));
  }, [letters, audio]);
  useEffect(() => audio.setVolume(settings.volume), [audio, settings.volume]);
  useEffect(() => () => audio.stop(), [audio]);

  // The clock runs from the first key press until the lesson is finished.
  useEffect(() => {
    if (!startedAt || result) return;
    const t = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(t);
  }, [startedAt, result]);

  const reset = useCallback(() => {
    setTyped("");
    setRaw("");
    prevRaw.current = "";
    setMistakes(0);
    setStartedAt(null);
    setResult(null);
    setSaveError(null);
    startedIso.current = null;
    requestAnimationFrame(() => box.current?.focus());
  }, []);

  const finish = useCallback(async (errors: number) => {
    if (!lesson || !startedAt) return;
    const seconds = Math.max(1, Math.round((Date.now() - startedAt) / 1000));
    try {
      const saved = await post<Session>("typing/sessions/", {
        mode: "lesson", lesson: lesson.id, started_at: startedIso.current, duration_seconds: seconds,
        total_characters: target.length, correct_characters: target.length, incorrect_characters: errors,
        finished: true,
      });
      setResult(saved);
      void mutate();
    } catch (e) {
      setSaveError(errorMessage(e));
    }
  }, [lesson, startedAt, target, mutate]);

  const update = useCallback((value: string) => {
    if (result) return;
    const ev = classify(prevRaw.current, value);
    prevRaw.current = value;
    setRaw(value);
    const units = lessonUnits(value, strict, true);
    const errors = mistakes + newMistakes(target, typed, units);
    setMistakes(errors);
    setTyped(units);
    if (!startedAt && units) {
      setStartedAt(Date.now());
      setNow(Date.now());
      startedIso.current = new Date().toISOString();
    }
    if (ev.type === "letter" && settings.letterSound !== "off") {
      const url = byChar.get(ev.char)?.audio_url;
      if (url) audio.play(url); // the letter's name; diacritics and control keys are never spoken
    }
    if (units.trimEnd() === target && target) void finish(errors);
  }, [result, strict, mistakes, target, typed, startedAt, settings.letterSound, byChar, audio, finish]);

  const insert = useCallback((chars: string) => {
    const el = box.current;
    const start = el?.selectionStart ?? prevRaw.current.length;
    const end = el?.selectionEnd ?? start;
    const value = prevRaw.current.slice(0, start) + chars + prevRaw.current.slice(end);
    update(value);
    const caret = start + chars.length;
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(caret, caret);
    });
  }, [update]);

  const backspace = useCallback(() => {
    const el = box.current;
    const start = el?.selectionStart ?? prevRaw.current.length;
    const end = el?.selectionEnd ?? start;
    const from = start === end ? Math.max(0, start - 1) : start;
    update(prevRaw.current.slice(0, from) + prevRaw.current.slice(end));
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(from, from);
    });
  }, [update]);

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    audio.unlock();
    if (e.key === "Shift") setShiftHeld(true);
    setPressed(e.code);
    if (!settings.mapEnglish || !isCharacterKey(e) || /[؀-ۿ]/.test(e.key)) return;
    const mapped = mapPhysicalKey(e.code, e.shiftKey);
    if (mapped) {
      e.preventDefault();
      insert(mapped);
    }
  }

  if (isLoading) return <LoadingState />;
  if (error || !lesson) return <ErrorState error={error} onRetry={() => mutate()} />;

  const states = compareUnits(target, typed);
  const hasError = states.includes("wrong");
  const nextChar = !hasError && typed.length < target.length ? target[typed.length] : null;
  const hint = nextChar === " " ? { code: "Space", shift: false } : nextChar ? keyForChar(nextChar) : null;
  const hintLetter = nextChar && nextChar !== " " ? byChar.get(nextChar) : null;
  const correctSoFar = states.filter((s) => s === "correct").length;
  const minutes = startedAt ? Math.max(1000, now - startedAt) / 60000 : 0;
  const liveWpm = startedAt && !result ? correctSoFar / 5 / minutes : 0;
  const typedCount = correctSoFar + mistakes;
  const liveAccuracy = typedCount ? (correctSoFar / typedCount) * 100 : 100;

  return (
    <div className="space-y-4">
      <PageHeader
        title={lesson.title_bn}
        description={`স্তর ${bnNum(lesson.level)}: ${lesson.level_label}`}
        actions={
          <Link href="/typing/lessons" className={buttonVariants({ variant: "outline" })}>
            <ArrowRight /> সব পাঠ
          </Link>
        }
      />

      <Card>
        <CardContent className="space-y-4 pt-6">
          <p lang="ar" dir="rtl" className="arabic text-3xl leading-loose sm:text-4xl" aria-label="যা টাইপ করবেন">
            {lessonWords(lesson.target_text, strict, typed).map((w, i) => (
              <span key={i}>
                <span className={cn("transition-colors", WORD_STYLE[w.state])}>{w.text}</span>{" "}
              </span>
            ))}
          </p>
          {(lesson.bengali_pronunciation || lesson.bengali_meaning) && (
            <div className="bengali space-y-1 text-sm">
              {lesson.bengali_pronunciation && <p>উচ্চারণ: {lesson.bengali_pronunciation}</p>}
              {lesson.bengali_meaning && <p className="text-muted-foreground">অর্থ: {lesson.bengali_meaning}</p>}
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2">
            {lesson.audio_url && (
              <Button type="button" variant="outline" size="sm"
                      onClick={() => { audio.unlock(); void audio.playWhenReady(backendFileUrl(lesson.audio_url!)); }}>
                <Volume2 /> পুরোটা শুনুন
              </Button>
            )}
            {lesson.audio_url && (
              <span className="bengali text-xs text-muted-foreground">(শুদ্ধ আরবি কণ্ঠ, আমাদের নিজস্ব সার্ভারে তৈরি)</span>
            )}
          </div>
          {lesson.instructions_bn && <p className="bengali text-sm text-muted-foreground">{lesson.instructions_bn}</p>}
        </CardContent>
      </Card>

      {result ? (
        <Card className="border-emerald-300 dark:border-emerald-800">
          <CardContent className="space-y-4 pt-6">
            <p className="bengali text-lg font-semibold">
              {Number(result.accuracy) >= 90 ? "অভিনন্দন! পাঠটি শেষ হয়েছে ✓" : "পাঠ শেষ — আরও নির্ভুল হলে ✓ পাবেন (৯০% দরকার)"}
            </p>
            <Stats wpm={Number(result.words_per_minute)} cpm={Number(result.characters_per_minute)}
                   accuracy={Number(result.accuracy)} seconds={result.duration_seconds} mistakes={result.incorrect_characters} />
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="outline" onClick={reset}><RotateCcw /> আবার করুন</Button>
              {next && (
                <Link href={`/typing/lessons/${next}`} className={buttonVariants()}>
                  পরের পাঠ <ArrowLeft />
                </Link>
              )}
            </div>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent className="space-y-3 pt-6">
            <div className="bengali flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
              {hasError ? (
                <span className="font-medium text-red-600">ভুল অক্ষর আছে — Backspace দিয়ে মুছে ঠিক করুন।</span>
              ) : nextChar ? (
                <span>
                  পরের অক্ষর:{" "}
                  <span lang="ar" className="arabic text-2xl">{nextChar === " " ? "␣" : nextChar}</span>
                  {nextChar === " " && " স্পেস"}
                  {hintLetter && ` (${hintLetter.bengali_pronunciation})`}
                </span>
              ) : null}
              {startedAt && (
                <span className="text-muted-foreground">
                  এখন: {bnNum(liveWpm.toFixed(0))} শব্দ/মিনিট · {bnNum(liveAccuracy.toFixed(0))}% নির্ভুল · ভুল {bnNum(mistakes)}
                </span>
              )}
            </div>
            <Textarea
              ref={box}
              dir="rtl"
              lang="ar"
              value={raw}
              autoFocus
              spellCheck={false}
              autoComplete="off"
              autoCorrect="off"
              rows={2}
              placeholder="এখানে টাইপ করুন…"
              className="arabic text-2xl leading-loose"
              onChange={(e) => update(e.target.value)}
              onKeyDown={onKeyDown}
              onKeyUp={(e) => { if (e.key === "Shift") setShiftHeld(false); setPressed(null); }}
              onPaste={(e) => e.preventDefault()} // a typing lesson must be typed
            />
            {saveError && (
              <p className="bengali text-sm text-red-600">
                ফল সংরক্ষণ হয়নি: {saveError}{" "}
                <Button type="button" size="sm" variant="outline" onClick={() => void finish(mistakes)}>আবার চেষ্টা</Button>
              </p>
            )}
            <div className="bengali flex flex-wrap items-center gap-4 text-sm">
              <label className="flex items-center gap-2">
                <Switch checked={settings.letterSound !== "off"}
                        onCheckedChange={(on) => setSettings((s) => ({ ...s, letterSound: on ? "name" : "off" }))} />
                অক্ষরের নাম শোনান
              </label>
              <label className="flex items-center gap-2">
                <Switch checked={settings.mapEnglish} onCheckedChange={(on) => setSettings((s) => ({ ...s, mapEnglish: on }))} />
                ইংরেজি কিবোর্ডে আরবি
              </label>
              <Button type="button" size="sm" variant="ghost" onClick={reset}><RotateCcw /> নতুন করে শুরু</Button>
            </div>
            <TypingKeyboard
              pressed={pressed}
              hint={hint}
              shiftHeld={shiftHeld}
              onKey={(chars, code) => { audio.unlock(); setPressed(code); insert(chars); }}
              onBackspace={backspace}
              onEnter={() => undefined}
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function Stats({ wpm, cpm, accuracy, seconds, mistakes }: {
  wpm: number; cpm: number; accuracy: number; seconds: number; mistakes: number;
}) {
  const items = [
    [bnNum(wpm.toFixed(1)), "শব্দ/মিনিট", "৫টি অক্ষর = ১ শব্দ ধরে হিসাব"],
    [bnNum(cpm.toFixed(0)), "অক্ষর/মিনিট", "সঠিক অক্ষর"],
    [`${bnNum(accuracy.toFixed(1))}%`, "নির্ভুলতা", `ভুল চাপ: ${bnNum(mistakes)}টি`],
    [`${bnNum(Math.floor(seconds / 60))}:${bnNum(String(seconds % 60).padStart(2, "0"))}`, "সময়", "মিনিট:সেকেন্ড"],
  ];
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {items.map(([value, label, note]) => (
        <div key={label} className="rounded-lg border p-3 text-center">
          <p className="text-2xl font-bold">{value}</p>
          <p className="bengali text-sm">{label}</p>
          <p className="bengali text-xs text-muted-foreground">{note}</p>
        </div>
      ))}
    </div>
  );
}
