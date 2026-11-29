"use client";

import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

export const COUNTRY_CODES = [
  { code: "+966", label: "🇸🇦 সৌদি আরব (+966)" },
  { code: "+880", label: "🇧🇩 বাংলাদেশ (+880)" },
  { code: "+971", label: "🇦🇪 আমিরাত (+971)" },
  { code: "+974", label: "🇶🇦 কাতার (+974)" },
  { code: "+965", label: "🇰🇼 কুয়েত (+965)" },
  { code: "+968", label: "🇴🇲 ওমান (+968)" },
  { code: "+973", label: "🇧🇭 বাহরাইন (+973)" },
];

/** "+966" + "055 123 4567" -> "+966551234567" (the local leading 0 is dropped). */
export function toInternational(countryCode: string, local: string) {
  const digits = local.replace(/\D/g, "").replace(/^0+/, "");
  return digits ? `${countryCode}${digits}` : "";
}

function firstError(data: Record<string, unknown>): string {
  for (const [k, v] of Object.entries(data)) {
    if (k === "message_bn" || k === "detail") continue;
    if (Array.isArray(v) && v.length) return String(v[0]);
  }
  return (data.message_bn as string) || "একটি সমস্যা হয়েছে।";
}

export function PhoneInput({ id, countryCode, setCountryCode, value, setValue }: {
  id: string; countryCode: string; setCountryCode: (v: string) => void; value: string; setValue: (v: string) => void;
}) {
  return (
    <div className="flex gap-2">
      <select aria-label="দেশের কোড" value={countryCode} onChange={(e) => setCountryCode(e.target.value)}
        className="h-11 w-40 shrink-0 rounded-lg border bg-background px-2 text-sm">
        {COUNTRY_CODES.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
      </select>
      <Input id={id} type="tel" inputMode="tel" autoComplete="tel-national" dir="ltr" value={value}
        onChange={(e) => setValue(e.target.value)} placeholder="05X XXX XXXX" className="h-11 text-base" required />
    </div>
  );
}

export function AuthCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-sidebar p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="space-y-2 text-center">
          <p dir="rtl" lang="ar" className="arabic text-3xl text-emerald">أَهْلًا وَسَهْلًا</p>
          <CardTitle className="text-2xl">{title}</CardTitle>
          <p className="text-sm text-muted-foreground">বাংলায় আরবি শিখুন — শূন্য থেকে সৌদিতে কথা বলা পর্যন্ত।</p>
        </CardHeader>
        <CardContent>{children}</CardContent>
      </Card>
    </div>
  );
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const params = useSearchParams();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [method, setMethod] = useState<"email" | "phone">("email");
  const [countryCode, setCountryCode] = useState("+966");
  const [phone, setPhone] = useState("");

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const form = Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<string, string>;
    const payload: Record<string, string> =
      mode === "login"
        ? { login: form.login, password: form.password }
        : {
            display_name: form.display_name ?? "",
            password: form.password,
            ...(method === "email" ? { email: form.email } : { phone: toInternational(countryCode, phone) }),
            ...(form.username ? { username: form.username } : {}),
          };
    try {
      const res = await fetch(`/api/auth/${mode}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(res.status === 429 ? "অনেকবার চেষ্টা করা হয়েছে। এক মিনিট পরে আবার চেষ্টা করুন।" : firstError(data));
        return;
      }
      const next = params.get("next");
      router.replace(next && next.startsWith("/") && !next.startsWith("//") ? next : mode === "register" ? "/start" : "/dashboard");
      router.refresh();
    } catch {
      setError("সার্ভারের সাথে যোগাযোগ করা যাচ্ছে না।");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title={mode === "login" ? "লগইন করুন" : "নতুন অ্যাকাউন্ট খুলুন"}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {mode === "login" ? (
          <>
            <div className="space-y-1.5">
              <Label htmlFor="login">ইমেইল, মোবাইল নম্বর বা ইউজারনেম</Label>
              <Input id="login" name="login" autoComplete="username" required className="h-11 text-base" dir="ltr" />
              <p className="text-xs text-muted-foreground">মোবাইল দিলে দেশের কোডসহ লিখুন, যেমন +9665XXXXXXXX</p>
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="password">পাসওয়ার্ড</Label>
                <Link href="/forgot-password" className="text-xs text-emerald underline">পাসওয়ার্ড ভুলে গেছেন?</Link>
              </div>
              <Input id="password" name="password" type="password" autoComplete="current-password" required className="h-11 text-base" />
            </div>
          </>
        ) : (
          <>
            <div className="space-y-1.5">
              <Label htmlFor="display_name">আপনার নাম</Label>
              <Input id="display_name" name="display_name" autoComplete="name" className="h-11 text-base" />
            </div>
            <div className="grid grid-cols-2 gap-1 rounded-lg bg-muted p-1" role="tablist" aria-label="নিবন্ধনের পদ্ধতি">
              {(["email", "phone"] as const).map((m) => (
                <button key={m} type="button" role="tab" aria-selected={method === m} onClick={() => setMethod(m)}
                  className={cn("rounded-md py-1.5 text-sm", method === m ? "bg-card font-semibold shadow-sm" : "text-muted-foreground")}>
                  {m === "email" ? "ইমেইল দিয়ে" : "মোবাইল দিয়ে"}
                </button>
              ))}
            </div>
            {method === "email" ? (
              <div className="space-y-1.5">
                <Label htmlFor="email">ইমেইল</Label>
                <Input id="email" name="email" type="email" autoComplete="email" required className="h-11 text-base" dir="ltr" />
              </div>
            ) : (
              <div className="space-y-1.5">
                <Label htmlFor="phone">মোবাইল নম্বর</Label>
                <PhoneInput id="phone" countryCode={countryCode} setCountryCode={setCountryCode} value={phone} setValue={setPhone} />
              </div>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="password">পাসওয়ার্ড</Label>
              <Input id="password" name="password" type="password" autoComplete="new-password" required className="h-11 text-base" />
              <p className="text-xs text-muted-foreground">কমপক্ষে ৮ অক্ষর, শুধু সংখ্যা নয়।</p>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="username">ইউজারনেম (ঐচ্ছিক, ইংরেজি অক্ষরে)</Label>
              <Input id="username" name="username" autoComplete="username" className="h-11 text-base" dir="ltr" />
            </div>
          </>
        )}
        {error && <p role="alert" className="rounded-lg bg-destructive/10 p-2.5 text-sm text-destructive">{error}</p>}
        <Button type="submit" disabled={busy} className="h-11 w-full text-base">
          {busy && <Loader2 className="animate-spin" />}
          {mode === "login" ? "লগইন" : "অ্যাকাউন্ট খুলুন"}
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-muted-foreground">
        {mode === "login" ? (
          <>অ্যাকাউন্ট নেই? <Link href="/register" className="font-medium text-emerald underline">নতুন অ্যাকাউন্ট খুলুন</Link></>
        ) : (
          <>আগে থেকেই অ্যাকাউন্ট আছে? <Link href="/login" className="font-medium text-emerald underline">লগইন করুন</Link></>
        )}
      </p>
    </AuthCard>
  );
}
