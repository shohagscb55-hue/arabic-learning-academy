"use client";

import { GraduationCap, Info, Timer, Volume2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { ErrorState, LoadingState, PageHeader } from "@/components/states";
import { TypingKeyboard } from "@/components/typing-keyboard";
import { TypingWordPanel } from "@/components/typing-word-panel";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { useApi } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { bnNum } from "@/lib/labels";
import { LetterAudio } from "@/lib/letter-audio";
import {
  arabicWords, classify, countLetters, isCharacterKey, mapPhysicalKey, wordAt, type TypedEvent,
} from "@/lib/typing";
import { useWordPronunciation } from "@/lib/use-word-pronunciation";
import { cn } from "@/lib/utils";

type Letter = components["schemas"]["ArabicLetter"];
type LetterSound = "name" | "sound" | "off";

interface Settings {
  letterSound: LetterSound;
  volume: number;
  mapEnglish: boolean;
  showKeyboard: boolean;
  queue: boolean;
  wordSound: boolean;
  autoWord: boolean;
  wordDelay: number;
  wordSpeed: string;
}

const DEFAULTS: Settings = {
  letterSound: "name", volume: 0.9, mapEnglish: false, showKeyboard: true, queue: false,
  wordSound: true, autoWord: true, wordDelay: 400, wordSpeed: "1.00",
};
const STORE = "typing-settings";

function useSettings(): [Settings, (patch: Partial<Settings>) => void] {
  const [s, setS] = useState<Settings>(DEFAULTS);
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORE) || "{}") as Partial<Settings>;
      // eslint-disable-next-line react-hooks/set-state-in-effect -- read once after mount (localStorage is client-only)
      setS({ ...DEFAULTS, ...saved });
    } catch {
      /* ignore broken settings */
    }
  }, []);
  const update = useCallback((patch: Partial<Settings>) => {
    setS((old) => {
      const next = { ...old, ...patch };
      localStorage.setItem(STORE, JSON.stringify(next));
      return next;
    });
  }, []);
  return [s, update];
}

const markOnCircle = (c: string) => (c.length === 1 && /[ً-ْٰ]/.test(c) ? `◌${c}` : c);

function LetterPanel({ letter, audio, note }: { letter: Letter | null; audio: LetterAudio; note: string | null }) {
  if (!letter) {
    return (
      <p className="bengali text-sm text-muted-foreground">
        {note ?? "একটি আরবি অক্ষর টাইপ করুন — এখানে অক্ষরটি, তার নাম আর উচ্চারণ দেখাবে।"}
      </p>
    );
  }
  const play = (url: string | null) => url && audio.play(url);
  const isMark = letter.kind === "diacritic";
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-4">
        <span lang="ar" className="arabic flex size-24 shrink-0 items-center justify-center rounded-2xl border bg-card text-6xl">
          {markOnCircle(letter.character)}
        </span>
        <div className="min-w-0 space-y-1">
          <p lang="ar" dir="rtl" className="arabic text-3xl">{letter.letter_name_ar}</p>
          <p className="bengali text-xl font-semibold">{letter.bengali_pronunciation}</p>
          <p className="bengali text-sm text-muted-foreground">
            {isMark ? `কাজ: ${letter.sound_bn}` : `আওয়াজ: ${letter.sound_bn}`}
            {letter.transliteration && <span className="ms-2 italic">({letter.transliteration})</span>}
          </p>
        </div>
      </div>
      {isMark ? (
        <p className="bengali text-sm text-muted-foreground">এটি হরকত — নিজে কোনো অক্ষর নয়, তাই আলাদা শব্দ বাজে না।</p>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" variant="outline" disabled={!letter.audio_url} onClick={() => play(letter.audio_url)}>
            <Volume2 /> নাম
          </Button>
          {letter.syllables_text && (
            <Button type="button" size="sm" variant="outline" disabled={!letter.syllables_audio_url}
                    onClick={() => play(letter.syllables_audio_url)}>
              <Volume2 /> আসল আওয়াজ <span lang="ar" className="arabic">{letter.syllables_text}</span>
            </Button>
          )}
          {letter.example_ar && (
            <Button type="button" size="sm" variant="outline" disabled={!letter.example_audio_url}
                    onClick={() => play(letter.example_audio_url)}>
              <Volume2 /> <span lang="ar" className="arabic">{letter.example_ar}</span>
              <span className="bengali">= {letter.example_bn} ({letter.example_meaning_bn})</span>
            </Button>
          )}
        </div>
      )}
      {letter.is_difficult && letter.sound_note_bn && (
        <p className="bengali rounded-lg border border-amber-300 bg-amber-50 p-2 text-sm dark:border-amber-700 dark:bg-amber-950/40">
          কঠিন আওয়াজ: {letter.sound_note_bn}
        </p>
      )}
    </div>
  );
}

function KeyboardGuide() {
  return (
    <details className="bengali rounded-lg border p-3 text-sm">
      <summary className="cursor-pointer font-medium">কম্পিউটার বা ফোনে আরবি কিবোর্ড চালু করবেন কীভাবে?</summary>
      <div className="mt-2 space-y-2 text-muted-foreground">
        <p><strong>Windows 10/11:</strong> Settings → Time &amp; language → Language &amp; region → “Add a language” →
          “Arabic (Saudi Arabia)” → Install। তারপর <kbd>Windows</kbd> + <kbd>Space</kbd> (বা <kbd>Alt</kbd> + <kbd>Shift</kbd>)
          চেপে ইংরেজি ↔ আরবি বদলান। টাস্কবারের ডান কোণে ENG / ARA দেখাবে।</p>
        <p><strong>Android (Gboard):</strong> যেকোনো লেখার ঘরে কিবোর্ড খুলে ⚙️ Settings → Languages → Add keyboard →
          “العربية” বেছে নিন। কিবোর্ডের 🌐 বোতাম চেপে ভাষা বদলান।</p>
        <p><strong>আরবি কিবোর্ড ইনস্টল নেই?</strong> নিচের “ইংরেজি কিবোর্ডে আরবি” চালু করুন — তখন Q চাপলে ض, L চাপলে م লেখা হবে
          (Windows আরবি ১০১ সাজানো অনুযায়ী)। অথবা পর্দার কিবোর্ডে চাপুন।</p>
        <p><strong>হরকত:</strong> Shift চেপে ধরে Q = যবর, A = যের, E = পেশ, X = সাকিন, ` (ESC-এর নিচে) = তাশদীদ;
          W / S / R = দুই যবর / দুই যের / দুই পেশ। Shift + H = أ, Shift + Y = إ, Shift + N = آ।</p>
      </div>
    </details>
  );
}

/** Arabic typing practice: every letter is named and spoken the moment it is typed. */
export default function TypingPage() {
  const { data: letters, error, isLoading, mutate } = useApi<Letter[]>("typing/letters/");
  const [settings, set] = useSettings();
  const [text, setText] = useState("");
  const [cursor, setCursor] = useState(0);
  const [current, setCurrent] = useState<Letter | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [pressed, setPressed] = useState<string | null>(null);
  const [shiftHeld, setShiftHeld] = useState(false);
  const [latinHint, setLatinHint] = useState(false);
  const prev = useRef("");
  const box = useRef<HTMLTextAreaElement>(null);
  const [audio] = useState(() => new LetterAudio()); // creates no AudioContext until first use
  const pressTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const byChar = useMemo(() => new Map((letters ?? []).map((l) => [l.character, l])), [letters]);
  const alphabet = useMemo(() => (letters ?? []).filter((l) => l.kind !== "diacritic"), [letters]);

  // Download every letter sound once, so a key press never waits for the network.
  useEffect(() => {
    if (!letters) return;
    const field = settings.letterSound === "sound" ? "syllables_audio_url" : "audio_url";
    void audio.preload(letters.map((l) => l[field] ?? l.audio_url).filter((u): u is string => !!u));
  }, [letters, audio, settings.letterSound]);

  useEffect(() => {
    audio.setVolume(settings.volume);
    audio.setMode(settings.queue ? "queue" : "interrupt");
  }, [audio, settings.volume, settings.queue]);

  useEffect(() => () => audio.stop(), [audio]);

  const flash = useCallback((code: string | null) => {
    setPressed(code);
    if (pressTimer.current) clearTimeout(pressTimer.current);
    pressTimer.current = setTimeout(() => setPressed(null), 180);
  }, []);

  const word = useWordPronunciation(audio, { speed: settings.wordSpeed });
  const [done, setDone] = useState<{ start: number; word: string } | null>(null);

  const react = useCallback((ev: TypedEvent, value: string, caret: number) => {
    if (ev.type === "letter") {
      const letter = byChar.get(ev.char) ?? null;
      setCurrent(letter);
      setNote(null);
      setLatinHint(false);
      if (letter && settings.letterSound !== "off") {
        const url = settings.letterSound === "sound" ? letter.syllables_audio_url ?? letter.audio_url : letter.audio_url;
        if (url) audio.play(url);
      }
    } else if (ev.type === "diacritic") {
      setCurrent(byChar.get(ev.char) ?? null); // shown, never spoken as a letter
    } else if (ev.type === "paste") {
      setCurrent(null);
      setNote(`${bnNum(countLetters(ev.text))}টি অক্ষর একসাথে বসানো হয়েছে — একে একে অক্ষরের শব্দ বাজবে না।`);
    } else if (ev.type === "space") {
      // Space / Enter finished the word before the cursor: pronounce the whole word (never per keystroke).
      const w = wordAt(value, Math.max(0, caret - 1));
      if (/[\u0621-\u064A]/.test(w.word)) {
        setDone({ start: w.start, word: w.word });
        if (settings.wordSound) word.wordDone(w.word, settings.autoWord, settings.wordDelay);
      }
    } else if (ev.type === "other" && /[A-Za-z]/.test(ev.text) && !settings.mapEnglish) {
      setLatinHint(true);
    }
  }, [audio, byChar, settings.letterSound, settings.mapEnglish, settings.wordSound, settings.autoWord,
      settings.wordDelay, word]);

  const update = useCallback((value: string, caret?: number) => {
    const ev = classify(prev.current, value);
    prev.current = value;
    setText(value);
    if (caret !== undefined) setCursor(caret);
    react(ev, value, caret ?? value.length);
  }, [react]);

  /** Insert at the cursor (on-screen keyboard and "English keyboard → Arabic" mode). */
  const insert = useCallback((chars: string) => {
    const el = box.current;
    const start = el?.selectionStart ?? prev.current.length;
    const end = el?.selectionEnd ?? start;
    const value = prev.current.slice(0, start) + chars + prev.current.slice(end);
    const caret = start + chars.length;
    update(value, caret);
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(caret, caret);
    });
  }, [update]);

  const backspace = useCallback(() => {
    const el = box.current;
    const start = el?.selectionStart ?? prev.current.length;
    const end = el?.selectionEnd ?? start;
    const from = start === end ? Math.max(0, start - 1) : start;
    const value = prev.current.slice(0, from) + prev.current.slice(end);
    update(value, from);
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(from, from);
    });
  }, [update]);

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    audio.unlock();
    if (e.key === "Shift") setShiftHeld(true);
    flash(e.code);
    if (!settings.mapEnglish || !isCharacterKey(e) || /[؀-ۿ]/.test(e.key)) return;
    const mapped = mapPhysicalKey(e.code, e.shiftKey);
    if (mapped) {
      e.preventDefault();
      insert(mapped);
    }
  }

  const words = arabicWords(text);
  const here = wordAt(text, cursor);

  if (isLoading) return <LoadingState />;
  if (error || !letters) return <ErrorState error={error} onRetry={() => void mutate()} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="আরবি টাইপিং"
        titleAr="تَدْرِيبُ الْكِتَابَةِ"
        description="আরবিতে টাইপ করুন — প্রতিটি অক্ষর চাপার সাথে সাথে তার নাম, বাংলা উচ্চারণ আর শব্দ পাবেন।"
        actions={
          <div className="flex flex-wrap gap-2">
            <Link href="/typing/lessons" className={buttonVariants()}>
              <GraduationCap /> ৮ স্তরের টাইপিং পাঠ
            </Link>
            <Link href="/typing/test" className={buttonVariants({ variant: "outline" })}>
              <Timer /> টাইপিং টেস্ট
            </Link>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-4">
          <Card>
            <CardContent className="space-y-3 pt-6">
              <Textarea
                ref={box}
                dir="rtl"
                lang="ar"
                value={text}
                onChange={(e) => update(e.target.value, e.target.selectionStart)}
                onSelect={(e) => setCursor(e.currentTarget.selectionStart)}
                onKeyDown={onKeyDown}
                onKeyUp={(e) => { if (e.key === "Shift") setShiftHeld(false); }}
                onPointerDown={() => audio.unlock()}
                placeholder="এখানে আরবিতে লিখুন… اُكْتُبْ هُنَا"
                aria-label="আরবি টাইপ করার ঘর"
                autoComplete="off"
                autoCorrect="off"
                spellCheck={false}
                className="arabic min-h-32 text-3xl leading-loose md:text-3xl"
              />
              {latinHint && (
                <p role="status" className="bengali flex items-start gap-1 text-sm text-amber-700 dark:text-amber-400">
                  <Info className="mt-0.5 size-4 shrink-0" />
                  ইংরেজি অক্ষর লেখা হচ্ছে — আপনার আরবি কিবোর্ড চালু নেই মনে হচ্ছে। নিচের “ইংরেজি কিবোর্ডে আরবি” চালু করুন,
                  অথবা Windows + Space চেপে আরবি কিবোর্ডে যান।
                </p>
              )}
              {words.length > 0 && (
                <p dir="rtl" lang="ar" className="arabic flex flex-wrap gap-x-2 text-xl leading-relaxed" aria-label="লেখা শব্দগুলো">
                  {text.split(/(\s+)/).map((part, i, all) => {
                    if (!part.trim()) return null;
                    const start = all.slice(0, i).join("").length;
                    const active = start === here.start && part === here.word;
                    const finished = done?.start === start && done.word === part;
                    return (
                      <span key={i} className={cn("rounded px-1", finished && "bg-amber-100 dark:bg-amber-900/50",
                                                  active && "bg-emerald-100 dark:bg-emerald-900/60")}>{part}</span>
                    );
                  })}
                </p>
              )}
              <div className="bengali flex flex-wrap justify-between gap-2 text-sm text-muted-foreground">
                <span>অক্ষর: {bnNum(countLetters(text))} · শব্দ: {bnNum(words.length)}</span>
                <Button type="button" size="sm" variant="ghost" onClick={() => { update("", 0); setCurrent(null); setNote(null); setDone(null); word.clear(); }}>
                  মুছে নতুন করে শুরু
                </Button>
              </div>
            </CardContent>
          </Card>

          {settings.showKeyboard && (
            <TypingKeyboard
              pressed={pressed}
              shiftHeld={shiftHeld}
              onKey={(chars, code) => { audio.unlock(); flash(code); insert(chars); }}
              onBackspace={backspace}
              onEnter={() => insert("\n")}
            />
          )}
          <KeyboardGuide />
        </div>

        <div className="space-y-4">
          <Card aria-live="polite">
            <CardHeader><CardTitle className="text-base">শেষ লেখা শব্দ</CardTitle></CardHeader>
            <CardContent><TypingWordPanel info={word.info} onReplay={word.replay} onRetry={word.retry} /></CardContent>
          </Card>

          <Card aria-live="polite">
            <CardHeader><CardTitle className="text-base">উচ্চারণ</CardTitle></CardHeader>
            <CardContent><LetterPanel letter={current} audio={audio} note={note} /></CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="text-base">সেটিংস</CardTitle></CardHeader>
            <CardContent className="bengali space-y-4 text-sm">
              <fieldset className="space-y-1.5">
                <legend className="font-medium">অক্ষর টাইপ করলে বাজবে</legend>
                <div className="flex flex-wrap gap-1.5">
                  {([["name", "অক্ষরের নাম"], ["sound", "আসল আওয়াজ"], ["off", "কিছু না"]] as const).map(([v, label]) => (
                    <Button key={v} type="button" size="sm" variant={settings.letterSound === v ? "default" : "outline"}
                            onClick={() => set({ letterSound: v })}>
                      {label}
                    </Button>
                  ))}
                </div>
                <p className="text-xs text-muted-foreground">
                  {settings.letterSound === "sound"
                    ? "আসল আওয়াজ = অক্ষরটি যবর, যের ও পেশ দিয়ে (যেমন مَ مِ مُ)। স্বর ছাড়া একা অক্ষরের আওয়াজ (ম্) ঠিকভাবে তৈরি করা যায় না, তাই সেটি বাজানো হয় না।"
                    : "যেমন م চাপলে শুনবেন “মীম” (مِيم)। নাম আর আসল আওয়াজ এক নয়।"}
                </p>
              </fieldset>
              <label className="flex items-center justify-between gap-3">
                <span>শব্দের জোর</span>
                <input type="range" min={0} max={1} step={0.05} value={settings.volume} aria-label="শব্দের জোর"
                       onChange={(e) => set({ volume: Number(e.target.value) })} className="w-36 accent-emerald-600" />
              </label>
              <label className="flex items-center justify-between gap-3">
                <span>দ্রুত টাইপে শব্দ লাইনে রাখুন (সর্বোচ্চ ৩টি)</span>
                <Switch checked={settings.queue} onCheckedChange={(v) => set({ queue: v })} />
              </label>
              <label className="flex items-center justify-between gap-3">
                <span>ইংরেজি কিবোর্ডে আরবি (Q → ض)</span>
                <Switch checked={settings.mapEnglish} onCheckedChange={(v) => set({ mapEnglish: v })} />
              </label>
              <label className="flex items-center justify-between gap-3">
                <span>Space চাপলে পুরো শব্দের উচ্চারণ</span>
                <Switch checked={settings.wordSound} onCheckedChange={(v) => set({ wordSound: v })} />
              </label>
              {settings.wordSound && (
                <>
                  <label className="flex items-center justify-between gap-3">
                    <span>শব্দ নিজে থেকে বাজবে (বন্ধ থাকলে 🔊 চাপুন)</span>
                    <Switch checked={settings.autoWord} onCheckedChange={(v) => set({ autoWord: v })} />
                  </label>
                  <label className="flex items-center justify-between gap-3">
                    <span>শব্দ বাজার আগে অপেক্ষা: {bnNum((settings.wordDelay / 1000).toFixed(1))} সে.</span>
                    <input type="range" min={0} max={2000} step={100} value={settings.wordDelay} aria-label="শব্দ বাজার আগে অপেক্ষা"
                           onChange={(e) => set({ wordDelay: Number(e.target.value) })} className="w-28 accent-emerald-600" />
                  </label>
                  <fieldset className="flex items-center justify-between gap-3">
                    <legend className="sr-only">শব্দের গতি</legend>
                    <span>শব্দের গতি</span>
                    <div className="flex gap-1">
                      {([["0.80", "ধীরে"], ["1.00", "স্বাভাবিক"]] as const).map(([v, label]) => (
                        <Button key={v} type="button" size="sm" variant={settings.wordSpeed === v ? "default" : "outline"}
                                onClick={() => set({ wordSpeed: v })}>{label}</Button>
                      ))}
                    </div>
                  </fieldset>
                </>
              )}
              <p className="text-xs text-muted-foreground">
                কণ্ঠ: শুদ্ধ আরবি (পুরুষ) — এখন এই একটিই কণ্ঠ আছে। সৌদি কথ্য শব্দ আপনার ডিভাইসের কণ্ঠে বাজে।
              </p>
              <label className="flex items-center justify-between gap-3">
                <span>পর্দার কিবোর্ড দেখাও</span>
                <Switch checked={settings.showKeyboard} onCheckedChange={(v) => set({ showKeyboard: v })} />
              </label>
            </CardContent>
          </Card>
        </div>
      </div>

      <Card>
        <CardHeader><CardTitle className="text-base">সব অক্ষর — চাপলে নাম শুনবেন</CardTitle></CardHeader>
        <CardContent>
          <div dir="rtl" className="grid grid-cols-5 gap-2 sm:grid-cols-8 lg:grid-cols-10">
            {alphabet.map((l) => (
              <button key={l.character} type="button" lang="ar"
                      onClick={() => { audio.unlock(); setCurrent(l); setNote(null); if (l.audio_url) audio.play(l.audio_url); }}
                      className={cn("flex flex-col items-center rounded-lg border bg-card p-2 hover:bg-muted",
                                    current?.character === l.character && "border-emerald-500",
                                    l.is_difficult && "border-amber-300 dark:border-amber-700")}>
                <span className="arabic text-2xl leading-none">{l.character}</span>
                <span className="bengali mt-1 text-xs text-muted-foreground">{l.bengali_pronunciation}</span>
              </button>
            ))}
          </div>
          <p className="bengali mt-2 text-xs text-muted-foreground">হলুদ দাগ = কঠিন আওয়াজ (বাংলায় নেই) — চাপলে কীভাবে বলতে হয় দেখাবে।</p>
        </CardContent>
      </Card>
    </div>
  );
}
