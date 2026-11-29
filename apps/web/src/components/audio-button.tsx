"use client";

import { Loader2, Volume2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { usePrefs } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { speakArabic, ttsSupported } from "@/lib/speech";
import type { Audio } from "@/lib/types";

/** Plays a recorded file when one exists, otherwise the browser's Arabic text-to-speech voice. */
export function AudioButton({
  text,
  audio,
  label = "শুনুন",
  size = "icon",
  slow = false,
  purpose = "main",
}: {
  text: string;
  audio?: Audio[];
  label?: string;
  size?: "icon" | "icon-sm" | "sm" | "default";
  slow?: boolean;
  /** Which stored recording to use: the word/phrase itself or its example sentence. */
  purpose?: "main" | "example";
}) {
  const { speechRate } = usePrefs();
  const [playing, setPlaying] = useState(false);

  async function play() {
    setPlaying(true);
    try {
      const file = audio?.find((a) => (a.purpose ?? "main") === purpose)?.file;
      if (file) {
        const el = new window.Audio(file);
        if (slow) el.playbackRate = 0.7; // browsers keep the pitch when slowing down
        await new Promise<void>((resolve, reject) => {
          el.onended = () => resolve();
          el.onerror = () => reject(new Error("audio"));
          void el.play().catch(reject);
        });
      } else if (ttsSupported()) {
        await speakArabic(text, slow ? Math.max(0.5, speechRate - 0.25) : speechRate);
      } else {
        toast.error("আপনার ব্রাউজারে আরবি উচ্চারণ শোনার সুবিধা নেই।");
      }
    } catch {
      toast.error("অডিও চালানো যায়নি।");
    } finally {
      setPlaying(false);
    }
  }

  const icon = playing ? <Loader2 className="animate-spin" /> : <Volume2 />;
  return (
    <Button
      type="button"
      variant="outline"
      size={size}
      onClick={play}
      aria-label={`${label}: ${text}`}
      title={label}
      className="shrink-0 border-emerald/40 text-emerald hover:bg-accent"
    >
      {icon}
      {size !== "icon" && size !== "icon-sm" && <span>{label}</span>}
    </Button>
  );
}
