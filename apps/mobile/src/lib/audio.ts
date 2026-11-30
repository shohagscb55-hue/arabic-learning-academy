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

export function playArabic(text: string, audio?: Audio[], opts: { purpose?: "main" | "example"; rate?: number } = {}) {
  stopAudio();
  const url = pickRecording(audio, opts.purpose);
  if (url) {
    current = createAudioPlayer(url);
    if (opts.rate) current.setPlaybackRate(opts.rate);
    current.play();
    return "recording" as const;
  }
  Speech.speak(text, { language: "ar-SA", rate: opts.rate ?? 0.8 });
  return "tts" as const;
}
