"use client";

import { AlertTriangle, Download, Keyboard, Loader2, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { ArabicKeyboard } from "@/components/arabic-keyboard";
import { PageHeader } from "@/components/states";
import { ArabicText } from "@/components/text";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, backendFileUrl, errorMessage, post, useApi, type Paginated } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { bnNum } from "@/lib/labels";
import { arabicVoice, speakArabic, ttsSupported } from "@/lib/speech";
import { cn } from "@/lib/utils";

type TTSAudio = components["schemas"]["TTSAudio"];
type TTSVoice = components["schemas"]["TTSVoice"];
type TTSHealth = components["schemas"]["TTSHealth"];
type TTSHistory = components["schemas"]["TTSHistory"];
type Dialect = components["schemas"]["TTSDialectEnum"];

const MAX_CHARS = 500;
const SPEEDS = [
  { value: "0.80", label: "ধীরে" },
  { value: "1.00", label: "স্বাভাবিক" },
  { value: "1.20", label: "দ্রুত" },
];
const EXAMPLES = ["السَّلَامُ عَلَيْكُمْ", "مَا اسْمُكَ؟", "هَذَا كِتَابٌ جَمِيلٌ.", "أَيْنَ الْمَسْجِدُ؟"];
const SAUDI_EXAMPLES = ["وش أخبارك؟", "كيف الحال؟", "أبغى قهوة لو سمحت.", "وين المسجد؟"];

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Wait for the server's speech worker (it usually needs well under a second). */
async function waitForAudio(id: string, signal: { cancelled: boolean }): Promise<TTSAudio> {
  for (let i = 0; i < 90 && !signal.cancelled; i++) {
    await sleep(i < 5 ? 500 : 1000);
    const job = await api<TTSAudio>(`tts/jobs/${id}/`);
    if (job.status === "done" || job.status === "failed") return job;
  }
  throw new Error("timeout");
}

function Player({ audio }: { audio: TTSAudio }) {
  if (!audio.audio_url) return null;
  const src = backendFileUrl(audio.audio_url);
  return (
    <div className="space-y-3">
      <audio key={src} controls autoPlay src={src} className="w-full" />
      <div className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
        {audio.duration_s != null && <span>দৈর্ঘ্য: {bnNum(audio.duration_s.toFixed(1))} সেকেন্ড</span>}
        <a href={src} download="arabic.wav" className="inline-flex items-center gap-1 underline">
          <Download className="size-4" /> ডাউনলোড (WAV)
        </a>
      </div>
      {audio.tashkeel === "catt" && audio.diacritized && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm dark:border-amber-700 dark:bg-amber-950/40">
          <p className="bengali mb-1 flex items-center gap-1 font-medium">
            <AlertTriangle className="size-4" /> আপনার লেখায় হরকত ছিল না — কণ্ঠ নিজে হরকত বসিয়ে পড়েছে:
          </p>
          <ArabicText size="md" keepHarakat>{audio.diacritized.replaceAll(" | ", "، ")}</ArabicText>
          <p className="bengali mt-1 text-muted-foreground">
            স্বয়ংক্রিয় হরকতে ভুল হতে পারে। সঠিক উচ্চারণের জন্য হরকতসহ লিখুন।
          </p>
        </div>
      )}
    </div>
  );
}

/** Type Arabic and hear it in the free, server-side Fusha voice. */
export default function ReadAloudPage() {
  const [text, setText] = useState("");
  const [dialect, setDialect] = useState<Dialect>("msa");
  const [speed, setSpeed] = useState("1.00");
  const [kb, setKb] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TTSAudio | null>(null);
  const cancel = useRef({ cancelled: false });

  const voices = useApi<TTSVoice[]>("tts/voices/");
  const health = useApi<TTSHealth>("tts/health/");
  const history = useApi<Paginated<TTSHistory>>("tts/history/?page_size=10");

  useEffect(() => () => { cancel.current.cancelled = true; }, []);

  const voice = voices.data?.find((v) => v.dialect === "msa");
  const saudiAvailable = !!voices.data?.some((v) => v.dialect === "saudi");
  const tooLong = text.length > MAX_CHARS;
  // No server voice speaks Saudi dialect yet: Saudi text is read by the device's own Arabic voice instead.
  const useDevice = dialect === "saudi" && !saudiAvailable;
  const [deviceVoice, setDeviceVoice] = useState<string | null>(null);

  async function speakOnDevice() {
    if (!ttsSupported()) {
      setError("আপনার ব্রাউজারে আরবি পড়ার সুবিধা নেই। Chrome ব্রাউজার ব্যবহার করুন।");
      return;
    }
    const v = await arabicVoice();
    if (!v) {
      setError("আপনার ডিভাইসে কোনো আরবি কণ্ঠ ইনস্টল করা নেই। ফোনের সেটিংস → \"Text-to-speech\" → Google ইঞ্জিন → " +
        "\"Install voice data\" থেকে Arabic ডাউনলোড করুন, তারপর আবার চেষ্টা করুন।");
      return;
    }
    setDeviceVoice(`${v.name} (${v.lang})`);
    setBusy(true);
    try {
      await speakArabic(text, Number(speed) * 0.9); // device voices sound fast at 1.0
    } finally {
      setBusy(false);
    }
  }

  async function speak() {
    setError(null);
    setResult(null);
    if (useDevice) return speakOnDevice();
    setBusy(true);
    cancel.current = { cancelled: false };
    try {
      let audio = await post<TTSAudio>("tts/generate/", { text, dialect, speed });
      if (audio.status !== "done") audio = await waitForAudio(audio.id, cancel.current);
      if (audio.status === "failed") setError("এই লেখাটির অডিও তৈরি করা যায়নি। লেখাটি একটু বদলে আবার চেষ্টা করুন।");
      else setResult(audio);
      void history.mutate();
    } catch (e) {
      setError(e instanceof Error && e.message === "timeout"
        ? "সার্ভার এখন ব্যস্ত। একটু পরে আবার চেষ্টা করুন।"
        : errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="আরবি পড়ে শোনান"
        titleAr="اِسْتَمِعْ إِلَى النُّطْقِ"
        description="যেকোনো আরবি লেখা লিখুন — আমাদের সার্ভারের বিনামূল্যের কণ্ঠ সেটি পড়ে শোনাবে। হরকতসহ লিখলে উচ্চারণ সবচেয়ে সঠিক হয়।"
      />

      {health.data && !health.data.ready && (
        <div className="bengali rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm dark:border-amber-700 dark:bg-amber-950/40">
          কণ্ঠ তৈরির ব্যবস্থা এই মুহূর্তে চালু নেই। কিছুক্ষণ পরে আবার চেষ্টা করুন।
        </div>
      )}

      <Card>
        <CardContent className="space-y-4 pt-6">
          <div className="space-y-2">
            <Textarea
              dir="rtl"
              lang="ar"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="هُنَا اكْتُبِ النَّصَّ الْعَرَبِيَّ…"
              aria-label="আরবি লেখা"
              aria-invalid={tooLong}
              className="arabic min-h-28 text-2xl leading-loose md:text-2xl"
            />
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <div className="flex flex-wrap gap-1.5">
                {(dialect === "saudi" ? SAUDI_EXAMPLES : EXAMPLES).map((ex) => (
                  <button key={ex} type="button" onClick={() => setText(ex)} lang="ar" dir="rtl"
                          className="arabic rounded-full border px-3 py-0.5 text-base hover:bg-muted">
                    {ex}
                  </button>
                ))}
              </div>
              <span className={cn("tabular-nums", tooLong ? "text-destructive" : "text-muted-foreground")}>
                {bnNum(text.length)}/{bnNum(MAX_CHARS)}
              </span>
            </div>
            <Button type="button" variant="ghost" size="sm" onClick={() => setKb((k) => !k)}>
              <Keyboard /> {kb ? "কিবোর্ড বন্ধ" : "আরবি কিবোর্ড"}
            </Button>
            {kb && <ArabicKeyboard onKey={(k) => setText((t) => t + k)} onBackspace={() => setText((t) => t.slice(0, -1))} />}
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <fieldset className="space-y-1.5">
              <legend className="text-sm font-medium">ভাষা</legend>
              <div className="flex gap-1.5">
                <Button type="button" size="sm" variant={dialect === "msa" ? "default" : "outline"} onClick={() => setDialect("msa")}>
                  শুদ্ধ আরবি (ফুসহা)
                </Button>
                <Button type="button" size="sm" variant={dialect === "saudi" ? "default" : "outline"} onClick={() => setDialect("saudi")}>
                  সৌদি কথ্য
                </Button>
              </div>
            </fieldset>
            <fieldset className="space-y-1.5">
              <legend className="text-sm font-medium">গতি</legend>
              <div className="flex gap-1.5">
                {SPEEDS.map((s) => (
                  <Button key={s.value} type="button" size="sm" variant={speed === s.value ? "default" : "outline"}
                          onClick={() => setSpeed(s.value)}>
                    {s.label}
                  </Button>
                ))}
              </div>
            </fieldset>
            <div className="space-y-1.5 text-sm">
              <p className="font-medium">কণ্ঠ</p>
              <p className="text-muted-foreground">
                {voice
                  ? `${voice.display_name_bn || voice.voice_name}${voice.gender_verified ? "" : " (লিঙ্গ যাচাই হয়নি)"}`
                  : voices.isLoading ? "লোড হচ্ছে…" : "কোনো কণ্ঠ চালু নেই"}
              </p>
            </div>
          </div>

          {useDevice && (
            <p className="bengali rounded-lg bg-muted p-3 text-sm">
              সৌদি কথ্য বাক্য পড়বে <strong>আপনার ফোন/কম্পিউটারের নিজের আরবি কণ্ঠ</strong> (সম্ভব হলে সৌদি আরবি, ar-SA)।
              আমাদের সার্ভারের কণ্ঠ শুধু শুদ্ধ আরবি পড়ে, তাই সৌদি বাক্যে সেটি ব্যবহার করা হয় না। ডিভাইসের কণ্ঠের উচ্চারণ
              পুরোপুরি কথ্য সৌদির মতো না-ও হতে পারে; এখানে ডাউনলোড করা যায় না।
              {deviceVoice && <span className="mt-1 block text-muted-foreground">ব্যবহৃত কণ্ঠ: {deviceVoice}</span>}
            </p>
          )}

          <Button type="button" onClick={() => void speak()} disabled={busy || !text.trim() || tooLong}>
            {busy ? <Loader2 className="animate-spin" /> : <Volume2 />}{" "}
            {busy ? (useDevice ? "পড়ছে…" : "তৈরি হচ্ছে…") : useDevice ? "ডিভাইসের কণ্ঠে শুনুন" : "শুনুন"}
          </Button>

          {error && <p role="alert" className="bengali text-sm text-destructive">{error}</p>}
          {result && <Player audio={result} />}
        </CardContent>
      </Card>

      {!!history.data?.results.length && (
        <Card>
          <CardHeader><CardTitle className="text-base">আগে শোনা লেখা</CardTitle></CardHeader>
          <CardContent className="divide-y">
            {history.data.results.map((h) => (
              <div key={h.id} className="flex items-center justify-between gap-3 py-2">
                <ArabicText size="md" keepHarakat className="min-w-0 flex-1 truncate">{h.audio.text}</ArabicText>
                {h.audio.audio_url ? (
                  <Button type="button" variant="outline" size="icon-sm" aria-label="আবার শুনুন"
                          onClick={() => { setResult(h.audio); setText(h.audio.text); }}>
                    <Volume2 />
                  </Button>
                ) : (
                  <span className="text-xs text-muted-foreground">{h.audio.status === "failed" ? "ব্যর্থ" : "অপেক্ষায়"}</span>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <p className="bengali text-xs text-muted-foreground">
        কণ্ঠ: Tiny-Voca Arabic (Apache-2.0), আমাদের নিজের সার্ভারে চলে — কোনো বাইরের সেবায় আপনার লেখা পাঠানো হয় না।
      </p>
    </div>
  );
}
