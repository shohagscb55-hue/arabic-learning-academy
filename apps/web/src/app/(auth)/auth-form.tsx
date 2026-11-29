"use client";

import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

type Field = { name: string; label: string; type?: string; autoComplete?: string; hint?: string };

function firstError(data: Record<string, unknown>): string {
  for (const [k, v] of Object.entries(data)) {
    if (k === "message_bn" || k === "detail") continue;
    if (Array.isArray(v) && v.length) return String(v[0]);
  }
  return (data.message_bn as string) || "একটি সমস্যা হয়েছে।";
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const params = useSearchParams();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fields: Field[] =
    mode === "login"
      ? [
          { name: "username", label: "ইউজারনেম", autoComplete: "username" },
          { name: "password", label: "পাসওয়ার্ড", type: "password", autoComplete: "current-password" },
        ]
      : [
          { name: "display_name", label: "আপনার নাম", autoComplete: "name" },
          { name: "username", label: "ইউজারনেম (ইংরেজি অক্ষরে)", autoComplete: "username" },
          { name: "email", label: "ইমেইল", type: "email", autoComplete: "email" },
          { name: "password", label: "পাসওয়ার্ড", type: "password", autoComplete: "new-password", hint: "কমপক্ষে ৮ অক্ষর, শুধু সংখ্যা নয়।" },
        ];

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const payload = Object.fromEntries(new FormData(e.currentTarget).entries());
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
    <div className="flex min-h-dvh items-center justify-center bg-sidebar p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="space-y-2 text-center">
          <p dir="rtl" lang="ar" className="arabic text-3xl text-emerald">أَهْلًا وَسَهْلًا</p>
          <CardTitle className="text-2xl">{mode === "login" ? "লগইন করুন" : "নতুন অ্যাকাউন্ট খুলুন"}</CardTitle>
          <p className="text-sm text-muted-foreground">বাংলায় আরবি শিখুন — শূন্য থেকে সৌদিতে কথা বলা পর্যন্ত।</p>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4" noValidate>
            {fields.map((f) => (
              <div key={f.name} className="space-y-1.5">
                <Label htmlFor={f.name}>{f.label}</Label>
                <Input id={f.name} name={f.name} type={f.type ?? "text"} autoComplete={f.autoComplete} required={f.name !== "display_name"} className="h-11 text-base" />
                {f.hint && <p className="text-xs text-muted-foreground">{f.hint}</p>}
              </div>
            ))}
            {error && (
              <p role="alert" className="rounded-lg bg-destructive/10 p-2.5 text-sm text-destructive">
                {error}
              </p>
            )}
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
        </CardContent>
      </Card>
    </div>
  );
}
