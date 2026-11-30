/** Pronunciation: the stored recording when there is one, otherwise the phone's Arabic text-to-speech voice. */
import { createAudioPlayer, type AudioPlayer } from "expo-audio";
import * as Speech from "expo-speech";

import { absoluteUrl } from "./config";
import type { Audio } from "./types";

let current: AudioPlayer | null = null;

export function pickRecording(audio: Audio[] | undefined, purpose: "main" | "example" = "main"): string | null {
  const file = audio?.find((a) => (a.purpose ?? "main") === purpose)?.file;
  return file ? absoluteUrl(file) : null;
}

export function stopAudio() {
  current?.pause();
  current?.remove();
  current = null;
  void Speech.stop();
}

let cachedVoice: string | null = null;

/**
 * The phone's Arabic text-to-speech voice (Saudi first), or null when none is installed — many Android phones
 * ship without one, and Speech.speak() then stays silent without any error.
 */
export async function findArabicVoice(): Promise<string | null> {
  if (cachedVoice) return cachedVoice;
  try {
    const voices = await Speech.getAvailableVoicesAsync();
    const arabic = voices.filter((v) => v.language?.toLowerCase().replace("_", "-").startsWith("ar"));
    const best = arabic.find((v) => /^ar-sa/i.test(v.language.replace("_", "-"))) ?? arabic[0];
    cachedVoice = best?.identifier ?? null; // not cached when missing: the learner may install one meanwhile
    return cachedVoice;
  } catch {
    return null;
  }
}

export type PlayResult = "recording" | "tts" | "no-voice";

export async function playArabic(text: string, audio?: Audio[],
                                 opts: { purpose?: "main" | "example"; rate?: number } = {}): Promise<PlayResult> {
  stopAudio();
  const url = pickRecording(audio, opts.purpose);
  if (url) {
    current = createAudioPlayer(url);
    if (opts.rate) current.setPlaybackRate(opts.rate);
    current.play();
    return "recording";
  }
  const voice = await findArabicVoice();
  if (!voice) return "no-voice";
  Speech.speak(text, { language: "ar-SA", voice, rate: opts.rate ?? 0.8 });
  return "tts";
}
