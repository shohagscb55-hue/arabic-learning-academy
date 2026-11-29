"use client";

import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorMessage, post } from "@/lib/api";

import { AuthCard } from "../auth-form";

/** Step 1: ask for a reset code. Step 2: enter the code and a new password. */
export default function ForgotPasswordPage() {
  const router = useRouter();
  const [login, setLogin] = useState("");
  const [step, setStep] = useState<1 | 2>(1);
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function requestCode(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await post<{ message_bn: string }>("auth/password/forgot/", { login });
      setInfo(r.message_bn);
      setStep(2);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function reset(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<string, string>;
    setBusy(true);
    setError(null);
    try {
      const r = await post<{ message_bn: string }>("auth/password/reset/", { login, code: f.code, new_password: f.new_password });
      toast.success(r.message_bn);
      router.replace("/login");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="পাসওয়ার্ড রিসেট">
      {step === 1 ? (
        <form onSubmit={requestCode} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="login">ইমেইল, মোবাইল নম্বর বা ইউজারনেম</Label>
            <Input id="login" value={login} onChange={(e) => setLogin(e.target.value)} required dir="ltr" className="h-11 text-base" />
          </div>
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <Button type="submit" disabled={busy || !login.trim()} className="h-11 w-full">
            {busy && <Loader2 className="animate-spin" />} রিসেট কোড পাঠান
          </Button>
        </form>
      ) : (
        <form onSubmit={reset} className="space-y-4">
          {info && <p className="rounded-lg bg-accent p-2.5 text-sm text-accent-foreground">{info}</p>}
          <div className="space-y-1.5">
            <Label htmlFor="code">৬ অঙ্কের কোড</Label>
            <Input id="code" name="code" inputMode="numeric" pattern="\d{6}" maxLength={6} required dir="ltr"
              autoComplete="one-time-code" className="h-11 text-center text-2xl tracking-[0.5em]" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="new_password">নতুন পাসওয়ার্ড</Label>
            <Input id="new_password" name="new_password" type="password" autoComplete="new-password" required className="h-11" />
          </div>
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <Button type="submit" disabled={busy} className="h-11 w-full">
            {busy && <Loader2 className="animate-spin" />} পাসওয়ার্ড পরিবর্তন করুন
          </Button>
          <button type="button" className="w-full text-sm text-muted-foreground underline" onClick={() => setStep(1)}>
            কোড পাননি? আবার পাঠান
          </button>
        </form>
      )}
      <p className="mt-4 text-center text-sm"><Link href="/login" className="text-emerald underline">লগইনে ফিরে যান</Link></p>
    </AuthCard>
  );
}
