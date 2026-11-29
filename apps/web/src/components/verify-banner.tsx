"use client";

import { MailCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { useUser } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { errorMessage, post } from "@/lib/api";

/** Shown until the learner's email (or phone, for phone-only accounts) is verified. */
export function VerifyBanner() {
  const { user, mutate } = useUser();
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState("");
  if (!user) return null;
  const channel: "email" | "sms" | null =
    user.email && !user.email_verified ? "email" : !user.email && user.phone && !user.phone_verified ? "sms" : null;
  if (!channel) return null;
  const target = channel === "email" ? user.email : user.phone;

  async function send() {
    setBusy(true);
    try {
      const r = await post<{ message_bn: string }>("auth/verify/request/", { channel });
      toast.success(r.message_bn);
      setSent(true);
    } catch (e) {
      toast.error(errorMessage(e));
      setSent(true); // a code may already have been sent at registration
    } finally {
      setBusy(false);
    }
  }

  async function confirm(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await post<{ message_bn: string }>("auth/verify/confirm/", { channel, code });
      toast.success(r.message_bn);
      mutate();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mb-5 flex flex-col gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-amber-950 sm:flex-row sm:items-center dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100">
      <MailCheck className="size-6 shrink-0" />
      <p className="flex-1 text-sm">
        আপনার {channel === "email" ? "ইমেইল" : "মোবাইল"} <span dir="ltr" className="font-semibold">{target}</span> এখনো যাচাই হয়নি।
        পাসওয়ার্ড ভুলে গেলে ফিরে পেতে এটি দরকার।
      </p>
      {!sent ? (
        <Button size="sm" variant="outline" onClick={send} disabled={busy}>কোড পাঠান</Button>
      ) : (
        <form onSubmit={confirm} className="flex gap-2">
          <Input value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} inputMode="numeric"
            autoComplete="one-time-code" placeholder="৬ অঙ্কের কোড" aria-label="যাচাই কোড" dir="ltr" className="h-8 w-32 bg-background text-center" />
          <Button size="sm" type="submit" disabled={busy || code.length !== 6}>যাচাই</Button>
          <Button size="sm" type="button" variant="ghost" onClick={send} disabled={busy}>আবার পাঠান</Button>
        </form>
      )}
    </div>
  );
}
