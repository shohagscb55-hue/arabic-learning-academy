"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, api, errorMessage } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import type { LetterAudio } from "@/lib/letter-audio";
import { speakArabic } from "@/lib/speech";
import { speakOnServer, TTSTimeout, ttsAudioSrc } from "@/lib/tts";

type Lookup = components["schemas"]["TypingWordLookup"];
export type WordMatch = components["schemas"]["TypingWordMatch"];

export type WordSource = "recording" | "server" | "device";

export interface WordInfo {
  word: string;
  status: "loading" | "ready" | "error";
  match: WordMatch | null;
  source?: WordSource;
  src?: string | null;       // audio URL (recording or server voice)
  diacritized?: string;      // what the server voice read when it added the vowels itself
  error?: string;
}

/**
 * Pronunciation of a completed word: the academy's own recording if the word is in a lesson, otherwise our free
 * server voice (once per word, cached), and the device voice for Saudi-dialect phrases. Never per keystroke.
 */
export function useWordPronunciation(audio: LetterAudio, opts: { speed: string }) {
  const [info, setInfo] = useState<WordInfo | null>(null);
  const cache = useRef(new Map<string, WordInfo>());
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef("");

  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  const play = useCallback(async (w: WordInfo) => {
    if (w.source === "device") {
      void speakArabic(w.match?.arabic ?? w.word, Number(opts.speed) * 0.85);
      return;
    }
    if (w.src && !(await audio.playWhenReady(w.src))) {
      setInfo((cur) => (cur?.word === w.word ? { ...cur, status: "error", error: "অডিও চালানো যায়নি।" } : cur));
    }
  }, [audio, opts.speed]);

  const resolve = useCallback(async (word: string, autoplay: boolean, force = false) => {
    latest.current = word;
    const cached = cache.current.get(`${word}|${opts.speed}`);
    if (cached && !force) {
      setInfo(cached);
      if (autoplay) void play(cached);
      return;
    }
    setInfo({ word, status: "loading", match: null });
    let match: WordMatch | null = null;
    try {
      match = (await api<Lookup>(`typing/words/lookup/?q=${encodeURIComponent(word)}`)).match;
    } catch {
      /* the meaning is optional: still try to pronounce the word */
    }
    let result: WordInfo;
    try {
      if (match?.audio_url) {
        result = { word, status: "ready", match, source: "recording", src: match.audio_url };
      } else if (match?.register === "saudi") {
        result = { word, status: "ready", match, source: "device" };
      } else {
        // A word from the lessons is read with the lesson's own tashkeel (better than guessing the vowels).
        const spoken = match?.exact ? match.arabic : word;
        const tts = await speakOnServer(spoken, { speed: opts.speed, saveHistory: false });
        if (tts.status !== "done") throw new Error("failed");
        result = { word, status: "ready", match, source: "server", src: ttsAudioSrc(tts),
                   diacritized: tts.tashkeel === "catt" ? tts.diacritized.replaceAll(" | ", " ") : undefined };
      }
    } catch (e) {
      const msg = e instanceof TTSTimeout ? "কণ্ঠ-সার্ভার এখন ব্যস্ত।"
        : e instanceof ApiError ? errorMessage(e) : "উচ্চারণ আনা যায়নি।";
      if (latest.current === word) setInfo({ word, status: "error", match, error: msg });
      return;
    }
    cache.current.set(`${word}|${opts.speed}`, result);
    if (latest.current !== word) return; // the learner already typed the next word
    setInfo(result);
    if (autoplay) void play(result);
  }, [opts.speed, play]);

  /** Called when a word is finished (Space / Enter). Waits `delayMs` so fast typists are not interrupted. */
  const wordDone = useCallback((word: string, autoplay: boolean, delayMs: number) => {
    if (timer.current) clearTimeout(timer.current);
    latest.current = word;
    timer.current = setTimeout(() => void resolve(word, autoplay), delayMs);
  }, [resolve]);

  const retry = useCallback(() => { if (info) void resolve(info.word, true, true); }, [info, resolve]);
  const replay = useCallback(() => { if (info?.status === "ready") void play(info); }, [info, play]);
  const clear = useCallback(() => { setInfo(null); latest.current = ""; }, []);

  return { info, wordDone, retry, replay, clear };
}
