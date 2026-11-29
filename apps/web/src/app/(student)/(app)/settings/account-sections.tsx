"use client";

import { CheckCircle2, Download, ImageUp, Loader2, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { useUser } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, backendFileUrl, del, errorMessage, patch, post } from "@/lib/api";

import { PhoneInput, toInternational } from "../../(auth)/auth-form";

const ROLE_BN: Record<string, string> = {
  super_admin: "সুপার অ্যাডমিন", admin: "অ্যাডমিন", content_manager: "কনটেন্ট ম্যানেজার", teacher: "শিক্ষক",
  student: "শিক্ষার্থী", premium_student: "প্রিমিয়াম শিক্ষার্থী",
};

export function AccountCard() {
  const { user, mutate } = useUser();
  const fileRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [countryCode, setCountryCode] = useState("+966");
  const [phone, setPhone] = useState("");
  if (!user) return null;
  const photo = user.profile.photo_url;

  async function uploadPhoto(file: File) {
    const fd = new FormData();
    fd.set("photo", file);
    setBusy(true);
    try {
      await api("profiles/me/photo/", { method: "POST", body: fd });
      toast.success("ছবি আপডেট হয়েছে।");
      mutate();
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function saveContact(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<string, string>;
    const body: Record<string, string | null> = { display_name: f.display_name, email: f.email || null };
    if (phone.trim()) body.phone = toInternational(countryCode, phone);
    try {
      await patch("users/me/", body);
      toast.success("তথ্য সংরক্ষিত হয়েছে। নতুন ইমেইল/মোবাইল হলে আবার যাচাই করতে হবে।");
      setPhone("");
      mutate();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  }

  return (
    <Card>
      <CardHeader><CardTitle className="text-lg">অ্যাকাউন্ট</CardTitle></CardHeader>
      <CardContent className="space-y-5">
        <div className="flex items-center gap-4">
          <div className="flex size-20 items-center justify-center overflow-hidden rounded-full bg-muted text-2xl font-bold">
            {photo ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={backendFileUrl(photo)} alt="প্রোফাইল ছবি" className="size-full object-cover" />
            ) : (
              (user.display_name || user.username).slice(0, 1).toUpperCase()
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" className="hidden"
              onChange={(e) => e.target.files?.[0] && uploadPhoto(e.target.files[0])} />
            <Button variant="outline" size="sm" onClick={() => fileRef.current?.click()} disabled={busy}>
              {busy ? <Loader2 className="animate-spin" /> : <ImageUp />} ছবি বদলান
            </Button>
            {photo && (
              <Button variant="ghost" size="sm" onClick={async () => { await del("profiles/me/photo/"); mutate(); }}>
                <Trash2 /> সরান
              </Button>
            )}
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 text-xs">
          {user.roles.map((r) => <span key={r} className="rounded-full bg-accent px-2.5 py-0.5 text-accent-foreground">{ROLE_BN[r] ?? r}</span>)}
        </div>
        <form onSubmit={saveContact} className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="display_name">নাম</Label>
            <Input id="display_name" name="display_name" defaultValue={user.display_name} />
          </div>
          <div className="space-y-1.5">
            <Label>ইউজারনেম</Label>
            <Input value={user.username} disabled dir="ltr" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="email" className="flex items-center gap-1">
              ইমেইল {user.email_verified && <CheckCircle2 className="size-4 text-emerald" aria-label="যাচাইকৃত" />}
            </Label>
            <Input id="email" name="email" type="email" defaultValue={user.email ?? ""} dir="ltr" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="phone" className="flex items-center gap-1">
              মোবাইল {user.phone && <span dir="ltr" className="text-muted-foreground">({user.phone})</span>}
              {user.phone_verified && <CheckCircle2 className="size-4 text-emerald" aria-label="যাচাইকৃত" />}
            </Label>
            <PhoneInput id="phone" countryCode={countryCode} setCountryCode={setCountryCode} value={phone} setValue={setPhone} />
            <p className="text-xs text-muted-foreground">নম্বর বদলাতে চাইলে নতুন নম্বর লিখুন, না হলে খালি রাখুন।</p>
          </div>
          <Button type="submit" className="sm:col-span-2 sm:w-fit">তথ্য সংরক্ষণ</Button>
        </form>
      </CardContent>
    </Card>
  );
}

export function PrivacyCard() {
  const { user } = useUser();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!user) return null;

  async function exportData() {
    setBusy(true);
    try {
      const res = await fetch(backendFileUrl("users/me/export/"));
      if (!res.ok) throw new Error();
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: `arabic-academy-data-${user!.id}.json` });
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast.error("ডেটা ডাউনলোড করা যায়নি। একটু পরে চেষ্টা করুন (ঘণ্টায় ৫ বার)।");
    } finally {
      setBusy(false);
    }
  }

  async function deleteAccount(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.currentTarget).entries());
    setBusy(true);
    try {
      const r = await post<{ message_bn: string }>("users/me/delete/", f);
      toast.success(r.message_bn);
      await fetch("/api/auth/logout", { method: "POST" });
      router.replace("/login");
      router.refresh();
    } catch (err) {
      toast.error(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Card className="border-destructive/30">
      <CardHeader><CardTitle className="text-lg">গোপনীয়তা ও ডেটা</CardTitle></CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">আপনার সব তথ্য (প্রোফাইল, অগ্রগতি, নোট, AI কথোপকথন) একটি ফাইলে ডাউনলোড করুন।</p>
          <Button variant="outline" onClick={exportData} disabled={busy}><Download /> ডেটা ডাউনলোড</Button>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
          <p className="text-sm text-muted-foreground">অ্যাকাউন্ট মুছলে এখনই বন্ধ হয়ে যাবে, ৩০ দিন পর সব তথ্য স্থায়ীভাবে মুছে যাবে।</p>
          <Button variant="destructive" onClick={() => setOpen(true)}><Trash2 /> অ্যাকাউন্ট মুছুন</Button>
        </div>
      </CardContent>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>অ্যাকাউন্ট মুছে ফেলবেন?</DialogTitle></DialogHeader>
          <form onSubmit={deleteAccount} className="space-y-3">
            <p className="text-sm">এটি করলে আপনি আর লগইন করতে পারবেন না। নিশ্চিত হলে নিচে <b dir="ltr">DELETE</b> লিখুন।</p>
            {user.has_password && <Input name="password" type="password" placeholder="আপনার পাসওয়ার্ড" autoComplete="current-password" required />}
            <Input name="confirm" placeholder="DELETE" dir="ltr" required />
            <Button type="submit" variant="destructive" disabled={busy} className="w-full">স্থায়ীভাবে মুছে ফেলুন</Button>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
