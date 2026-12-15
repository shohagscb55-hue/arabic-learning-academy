"use client";

import { api, backendFileUrl, post } from "@/lib/api";
import type { components } from "@/lib/api-schema";

export type TTSAudio = components["schemas"]["TTSAudio"];

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export class TTSTimeout extends Error {
  constructor() {
    super("timeout");
  }
}

/** Wait for the server's speech worker (usually well under a second). */
export async function waitForAudio(id: string, signal: { cancelled: boolean } = { cancelled: false }): Promise<TTSAudio> {
  for (let i = 0; i < 90 && !signal.cancelled; i++) {
    await sleep(i < 5 ? 400 : 1000);
    const job = await api<TTSAudio>(`tts/jobs/${id}/`);
    if (job.status === "done" || job.status === "failed") return job;
  }
  throw new TTSTimeout();
}

/** Ask the free server voice for speech and wait until it is ready. Throws ApiError / TTSTimeout. */
export async function speakOnServer(
  text: string,
  opts: { dialect?: "msa" | "saudi"; speed?: string; saveHistory?: boolean; signal?: { cancelled: boolean } } = {},
): Promise<TTSAudio> {
  let audio = await post<TTSAudio>("tts/generate/", {
    text, dialect: opts.dialect ?? "msa", speed: opts.speed ?? "1.00", save_history: opts.saveHistory ?? true,
  });
  if (audio.status !== "done") audio = await waitForAudio(audio.id, opts.signal);
  return audio;
}

/** Same-origin URL of a finished audio (through the website's proxy). */
export function ttsAudioSrc(audio: TTSAudio): string | null {
  return audio.audio_url ? backendFileUrl(audio.audio_url) : null;
}
