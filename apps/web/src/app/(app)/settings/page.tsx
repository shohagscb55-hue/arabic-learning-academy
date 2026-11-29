"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { AudioButton } from "@/components/audio-button";
import { useUser } from "@/components/providers";
import { LoadingState, PageHeader } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { errorMessage, patch, post } from "@/lib/api";
import { useMounted } from "@/lib/use-mounted";

import { AccountCard, PrivacyCard } from "./account-sections";
import type { Profile } from "@/lib/types";

const GOALS: [string, string][] = [
  ["understand_saudis", "সৌদিদের কথা বোঝা"], ["speak_saudi", "সৌদি আরবি বলা"], ["understand_fusha", "প্রমিত আরবি বোঝা"],
  ["work", "কাজে যোগাযোগ"], ["culture", "সৌদি সংস্কৃতি বোঝা"], ["reading", "আরবি লেখা পড়া ও বোঝা"],
];

function ProfileForm({ profile, onSaved }: { profile: Profile; onSaved: () => void }) {
  const [p, setP] = useState<Profile>(profile);
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setP((x) => ({ ...x, [k]: v }));

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await patch("auth/profile/", p);
      toast.success("সেটিংস সংরক্ষিত হয়েছে।");
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const select = "h-10 w-full rounded-lg border bg-background px-2";
  return (
    <form onSubmit={save} className="space-y-6">
      <Card>
        <CardHeader><CardTitle className="text-lg">ব্যক্তিগত তথ্য</CardTitle></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5"><Label htmlFor="interface_language">অ্যাপের ভাষা</Label>
            <select id="interface_language" className={select} value={p.interface_language} onChange={(e) => set("interface_language", e.target.value as Profile["interface_language"])}>
              <option value="bn">বাংলা</option><option value="en">English</option><option value="ar">العربية</option>
            </select>
            <p className="text-xs text-muted-foreground">ইংরেজি ও আরবি ইন্টারফেস শীঘ্রই আসছে।</p></div>
          <div className="space-y-1.5"><Label>মাতৃভাষা</Label><Input value={p.native_language} onChange={(e) => set("native_language", e.target.value)} /></div>
          <div className="space-y-1.5"><Label>জাতীয়তা</Label><Input value={p.nationality} onChange={(e) => set("nationality", e.target.value)} /></div>
          <div className="space-y-1.5"><Label>বর্তমান দেশ</Label><Input value={p.current_country} onChange={(e) => set("current_country", e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="address_form">আরবিতে আমাকে সম্বোধন করবে</Label>
            <select id="address_form" className={select} value={p.address_form} onChange={(e) => set("address_form", e.target.value as Profile["address_form"])}>
              <option value="m">পুরুষবাচক রূপে (كَيْفَ حَالُكَ)</option>
              <option value="f">স্ত্রীবাচক রূপে (كَيْفَ حَالُكِ)</option>
            </select></div>
          <div className="space-y-1.5"><Label htmlFor="arabic_level">আরবির স্তর</Label>
            <select id="arabic_level" className={select} value={p.arabic_level} onChange={(e) => set("arabic_level", e.target.value as Profile["arabic_level"])}>
              <option value="absolute_beginner">একদম নতুন</option><option value="beginner">প্রাথমিক</option>
              <option value="intermediate">মধ্যম</option><option value="advanced">উচ্চতর</option>
            </select></div>
          <div className="space-y-1.5"><Label htmlFor="english_level">ইংরেজির স্তর</Label>
            <select id="english_level" className={select} value={p.english_level} onChange={(e) => set("english_level", e.target.value as Profile["english_level"])}>
              <option value="none">জানি না</option><option value="basic">সামান্য</option><option value="good">ভালো</option>
            </select></div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-lg">শেখার লক্ষ্য</CardTitle></CardHeader>
        <CardContent className="grid gap-2 sm:grid-cols-2">
          {GOALS.map(([k, label]) => (
            <label key={k} className="flex items-center gap-2 rounded-lg border p-3">
              <input type="checkbox" checked={p.goals.includes(k)} onChange={(e) => set("goals", e.target.checked ? [...p.goals, k] : p.goals.filter((g) => g !== k))} />
              {label}
            </label>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-lg">শেখার পছন্দ</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <label className="flex items-center justify-between gap-3"><span>ইংরেজি অনুবাদও দেখাও</span><Switch checked={p.show_english} onCheckedChange={(v) => set("show_english", v)} /></label>
          <label className="flex items-center justify-between gap-3"><span>আরবিতে হরকত (যবর/যের/পেশ) দেখাও</span><Switch checked={p.show_harakat} onCheckedChange={(v) => set("show_harakat", v)} /></label>
          <div className="space-y-1.5">
            <Label htmlFor="daily">প্রতিদিনের লক্ষ্য: {p.daily_target_minutes} মিনিট</Label>
            <input id="daily" type="range" min={10} max={120} step={5} value={p.daily_target_minutes} onChange={(e) => set("daily_target_minutes", Number(e.target.value))} className="w-full accent-[var(--emerald)]" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="rate">উচ্চারণের গতি: {p.speech_rate.toFixed(2)}×</Label>
            <div className="flex items-center gap-3">
              <input id="rate" type="range" min={0.5} max={1.5} step={0.05} value={p.speech_rate} onChange={(e) => set("speech_rate", Number(e.target.value))} className="flex-1 accent-[var(--emerald)]" />
              <AudioButton text="السَّلَامُ عَلَيْكُم" size="icon-sm" />
            </div>
          </div>
          <p className="text-sm text-muted-foreground">AI শিক্ষকের কঠিনতার স্তর: {p.ai_difficulty}/১০ (আপনার উত্তরের ভিত্তিতে নিজে থেকে বদলায়)</p>
        </CardContent>
      </Card>
      <Button type="submit" size="lg" disabled={busy}>সংরক্ষণ করুন</Button>
    </form>
  );
}

function PasswordForm({ hasPassword }: { hasPassword: boolean }) {
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    setBusy(true);
    try {
      await post("auth/change-password/", Object.fromEntries(new FormData(form).entries()));
      toast.success("পাসওয়ার্ড পরিবর্তন হয়েছে।");
      form.reset();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card>
      <CardHeader><CardTitle className="text-lg">পাসওয়ার্ড পরিবর্তন</CardTitle></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-3">
          {hasPassword && <Input name="old_password" type="password" placeholder="পুরোনো পাসওয়ার্ড" autoComplete="current-password" required />}
          <Input name="new_password" type="password" placeholder="নতুন পাসওয়ার্ড" autoComplete="new-password" required />
          <Button type="submit" disabled={busy}>পরিবর্তন করুন</Button>
        </form>
      </CardContent>
    </Card>
  );
}

export default function SettingsPage() {
  const { user, mutate } = useUser();
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = useMounted();
  return (
    <div className="space-y-6">
      <PageHeader titleAr="الإِعْدَادَات" title="সেটিংস" description="আপনার শেখার প্রোফাইল ও পছন্দ ঠিক করুন।"
        actions={mounted && (
          <Button variant="outline" onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>
            {resolvedTheme === "dark" ? <Sun /> : <Moon />} {resolvedTheme === "dark" ? "লাইট মোড" : "ডার্ক মোড"}
          </Button>
        )} />
      <AccountCard />
      {!user ? <LoadingState rows={3} /> : <ProfileForm key={user.profile.updated_at ?? "p"} profile={user.profile} onSaved={mutate} />}
      <PasswordForm hasPassword={user?.has_password ?? true} />
      <PrivacyCard />
    </div>
  );
}
