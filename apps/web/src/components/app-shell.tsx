"use client";

import { BookOpen, BookText, Bot, ClipboardCheck, ClipboardList, GraduationCap, Headphones, Landmark, LayoutDashboard, LogOut, Menu, MessagesSquare, Mic, PlayCircle, Rocket, RotateCcw, Settings, TrendingUp } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { useUser } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

export const NAV = [
  { href: "/dashboard", label: "ড্যাশবোর্ড", icon: LayoutDashboard },
  { href: "/start", label: "শেখা শুরু করুন", icon: Rocket },
  { href: "/madinah", label: "মদিনা আরবি", icon: BookOpen },
  { href: "/bayna-yadayk", label: "বাইনা ইয়াদাইক", icon: BookText },
  { href: "/saudi", label: "সৌদি আরবি", icon: MessagesSquare },
  { href: "/vocabulary", label: "শব্দভান্ডার", icon: GraduationCap },
  { href: "/revision", label: "রিভিশন", icon: RotateCcw },
  { href: "/listening", label: "শোনার অনুশীলন", icon: Headphones },
  { href: "/speaking", label: "বলার অনুশীলন", icon: Mic },
  { href: "/youtube", label: "ইউটিউব শিক্ষা", icon: PlayCircle },
  { href: "/culture", label: "সৌদি সংস্কৃতি", icon: Landmark },
  { href: "/ai-teacher", label: "AI শিক্ষক", icon: Bot },
  { href: "/exams", label: "পরীক্ষা", icon: ClipboardCheck },
  { href: "/progress", label: "অগ্রগতি", icon: TrendingUp },
  { href: "/settings", label: "সেটিংস", icon: Settings },
] as const;

const AUTHOR_ROLES = ["super_admin", "admin", "content_manager", "teacher"];

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const { user } = useUser();
  const isAuthor = !!user && (user.is_staff || user.roles.some((r) => AUTHOR_ROLES.includes(r)));
  const items = isAuthor ? [...NAV, { href: "/cms", label: "কনটেন্ট প্যানেল", icon: ClipboardList }] : NAV;
  return (
    <nav aria-label="প্রধান মেনু" className="flex flex-col gap-0.5">
      {items.map(({ href, label, icon: Icon }) => {
        const active = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-3 rounded-lg px-3 py-2.5 text-[0.95rem] transition-colors",
              active
                ? "bg-sidebar-primary font-semibold text-sidebar-primary-foreground"
                : "text-sidebar-foreground/85 hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
            )}
          >
            <Icon className="size-5 shrink-0" />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

function Brand() {
  return (
    <Link href="/dashboard" className="flex items-center gap-3 px-2">
      <span className="flex size-10 items-center justify-center rounded-xl bg-sidebar-primary text-xl text-sidebar-primary-foreground">
        <span lang="ar" className="arabic leading-none">ع</span>
      </span>
      <span className="leading-tight">
        <span className="block font-bold text-sidebar-foreground">আরবি একাডেমি</span>
        <span dir="rtl" lang="ar" className="arabic block text-sm text-sidebar-foreground/70">أَكَادِيمِيَّة العَرَبِيَّة</span>
      </span>
    </Link>
  );
}

function UserFooter() {
  const { user } = useUser();
  const router = useRouter();
  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
    router.refresh();
  }
  return (
    <div className="mt-auto border-t border-sidebar-border pt-3">
      <p className="truncate px-3 text-sm text-sidebar-foreground/80">{user?.display_name || user?.username || "…"}</p>
      {user?.is_guest ? (
        <p className="px-3 pt-1 text-xs text-sidebar-foreground/60">অতিথি হিসেবে শিখছেন — অগ্রগতি এই ব্রাউজারে সংরক্ষিত থাকে।</p>
      ) : (
      <button
        onClick={logout}
        className="mt-1 flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-sidebar-foreground/80 hover:bg-sidebar-accent"
      >
        <LogOut className="size-4" /> লগআউট
      </button>
      )}
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col gap-5 overflow-y-auto bg-sidebar p-4 lg:flex">
        <Brand />
        <NavLinks />
        <UserFooter />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b bg-sidebar px-4 py-2.5 lg:hidden">
          <Button variant="ghost" size="icon" onClick={() => setOpen(true)} aria-label="মেনু খুলুন" className="text-sidebar-foreground hover:bg-sidebar-accent">
            <Menu />
          </Button>
          <Brand />
        </header>
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetContent side="left" className="flex w-72 flex-col gap-5 overflow-y-auto bg-sidebar p-4">
            <SheetTitle className="sr-only">মেনু</SheetTitle>
            <Brand />
            <NavLinks onNavigate={() => setOpen(false)} />
            <UserFooter />
          </SheetContent>
        </Sheet>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:py-8">{children}</main>
        <footer className="mx-auto w-full max-w-6xl px-4 pb-6 text-xs text-muted-foreground sm:px-6">
          {/* Required attribution for audio generated on the ElevenLabs free plan. */}
          কিছু উচ্চারণ অডিও{" "}
          <a href="https://elevenlabs.io" target="_blank" rel="noopener noreferrer" className="underline">
            ElevenLabs (elevenlabs.io)
          </a>{" "}
          দিয়ে তৈরি।
        </footer>
      </div>
    </div>
  );
}

