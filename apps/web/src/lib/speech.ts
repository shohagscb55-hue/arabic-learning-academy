"use client";

/**
 * Browser speech helpers.
 * - TTS: Web Speech API (speechSynthesis), preferring an Arabic (Saudi) voice.
 * - STT: SpeechRecognition (Chrome/Edge/Android), lang ar-SA.
 * Both are optional browser features; callers must handle `isSupported() === false`.
 */

let cachedVoices: SpeechSynthesisVoice[] = [];

function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return Promise.resolve([]);
  const now = window.speechSynthesis.getVoices();
  if (now.length) {
    cachedVoices = now;
    return Promise.resolve(now);
  }
  return new Promise((resolve) => {
    const done = () => {
      cachedVoices = window.speechSynthesis.getVoices();
      resolve(cachedVoices);
    };
    window.speechSynthesis.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1200);
  });
}

export function ttsSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export async function arabicVoice(): Promise<SpeechSynthesisVoice | undefined> {
  const voices = cachedVoices.length ? cachedVoices : await loadVoices();
  return (
    voices.find((v) => v.lang?.toLowerCase() === "ar-sa") ||
    voices.find((v) => v.lang?.toLowerCase().startsWith("ar"))
  );
}

export async function speakArabic(text: string, rate = 0.8): Promise<void> {
  if (!ttsSupported() || !text.trim()) return;
  const synth = window.speechSynthesis;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "ar-SA";
  u.rate = rate;
  const voice = await arabicVoice();
  if (voice) u.voice = voice;
  return new Promise((resolve) => {
    u.onend = () => resolve();
    u.onerror = () => resolve();
    synth.speak(u);
  });
}

// ------------------------------------------------------------------ speech recognition
type RecognitionCtor = new () => {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string; confidence: number }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
};

function getRecognition(): RecognitionCtor | undefined {
  if (typeof window === "undefined") return undefined;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition || w.webkitSpeechRecognition;
}

export function sttSupported() {
  return !!getRecognition();
}

export type RecognitionResult = { transcript: string; alternatives: string[]; confidence: number };

const STT_ERRORS_BN: Record<string, string> = {
  "not-allowed": "মাইক্রোফোন ব্যবহারের অনুমতি দেওয়া হয়নি। ব্রাউজারের সেটিংস থেকে অনুমতি দিন।",
  "no-speech": "কোনো কথা শোনা যায়নি। আবার চেষ্টা করুন।",
  "audio-capture": "মাইক্রোফোন পাওয়া যায়নি।",
  network: "স্পিচ রিকগনিশনের জন্য ইন্টারনেট দরকার।",
};

/** Listen once in Arabic. Returns a stop() function. */
export function listenArabic(onResult: (r: RecognitionResult) => void, onError: (msgBn: string) => void, onEnd?: () => void) {
  const Ctor = getRecognition();
  if (!Ctor) {
    onError("আপনার ব্রাউজারে কথা চেনার সুবিধা নেই। Chrome ব্যবহার করুন।");
    return () => undefined;
  }
  const rec = new Ctor();
  rec.lang = "ar-SA";
  rec.interimResults = false;
  rec.maxAlternatives = 3;
  rec.continuous = false;
  rec.onresult = (e) => {
    const first = e.results[0];
    const alts = Array.from({ length: first.length }, (_, i) => first[i].transcript);
    onResult({ transcript: alts[0] ?? "", alternatives: alts, confidence: first[0]?.confidence ?? 0 });
  };
  rec.onerror = (e) => onError(STT_ERRORS_BN[e.error] ?? "কথা চিনতে সমস্যা হয়েছে। আবার চেষ্টা করুন।");
  rec.onend = () => onEnd?.();
  rec.start();
  return () => rec.stop();
}

// ------------------------------------------------------------------ recording
export function recordingSupported() {
  return typeof window !== "undefined" && !!navigator.mediaDevices?.getUserMedia && "MediaRecorder" in window;
}

export async function startRecording(): Promise<{ stop: () => Promise<Blob> }> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const recorder = new MediaRecorder(stream);
  const chunks: BlobPart[] = [];
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  recorder.start();
  return {
    stop: () =>
      new Promise<Blob>((resolve) => {
        recorder.onstop = () => {
          stream.getTracks().forEach((t) => t.stop());
          resolve(new Blob(chunks, { type: recorder.mimeType || "audio/webm" }));
        };
        recorder.stop();
      }),
  };
}

/** Server speech-to-text for browsers without built-in recognition. Returns the recognised Arabic text. */
export async function transcribeOnServer(blob: Blob): Promise<string> {
  const ext = blob.type.includes("ogg") ? "ogg" : blob.type.includes("mp4") ? "m4a" : "webm";
  const form = new FormData();
  form.append("audio", blob, `speech.${ext}`);
  const { api } = await import("@/lib/api");
  const r = await api<{ text: string; provider: string }>("audio/transcribe/", { method: "POST", body: form });
  return r.text;
}

// ------------------------------------------------------------------ comparison
const DIACRITICS = /[ؐ-ًؚ-ٰٟۖ-ۭـ]/g;

export function normalizeArabic(s: string) {
  return (s || "")
    .normalize("NFC")
    .replace(DIACRITICS, "")
    .replace(/[أإآٱ]/g, "ا")
    .replace(/[ىئ]/g, "ي")
    .replace(/ؤ/g, "و")
    .replace(/ة/g, "ه")
    .replace(/[^ء-ي\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function levenshtein(a: string, b: string) {
  const prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    let last = prev[0];
    prev[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const tmp = prev[j];
      prev[j] = Math.min(prev[j] + 1, prev[j - 1] + 1, last + (a[i - 1] === b[j - 1] ? 0 : 1));
      last = tmp;
    }
  }
  return prev[b.length];
}

/** 0–100 similarity between what was recognised and the target phrase (harakat ignored). */
export function pronunciationScore(target: string, heard: string[]): number {
  const t = normalizeArabic(target).replace(/ /g, "");
  if (!t) return 0;
  let best = 0;
  for (const h of heard) {
    const n = normalizeArabic(h).replace(/ /g, "");
    if (!n) continue;
    best = Math.max(best, 1 - levenshtein(t, n) / Math.max(t.length, n.length));
  }
  return Math.round(best * 100);
}
