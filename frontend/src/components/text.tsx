"use client";

import type { ComponentProps } from "react";

import { usePrefs } from "@/components/providers";
import { cn } from "@/lib/utils";

const SIZES = {
  sm: "text-lg",
  md: "text-2xl",
  lg: "text-3xl sm:text-4xl",
  xl: "text-4xl sm:text-5xl",
} as const;

const HARAKAT = /[ً-ٰٟ]/g;

/** Arabic is always its own RTL block so it never breaks the surrounding Bengali layout. */
export function ArabicText({
  children,
  size = "md",
  className,
  as: Tag = "p",
  keepHarakat = false,
  ...props
}: { children: string; size?: keyof typeof SIZES; as?: "p" | "span" | "div" | "h1" | "h2" | "h3"; keepHarakat?: boolean } & Omit<
  ComponentProps<"p">,
  "children"
>) {
  const { showHarakat } = usePrefs();
  const text = showHarakat || keepHarakat ? children : children.replace(HARAKAT, "");
  return (
    <Tag dir="rtl" lang="ar" className={cn("arabic", SIZES[size], className)} {...props}>
      {text}
    </Tag>
  );
}

export function BengaliText({ children, className, as: Tag = "p", ...props }: { as?: "p" | "span" | "div" } & ComponentProps<"p">) {
  return (
    <Tag dir="ltr" lang="bn" className={cn("bengali", className)} {...props}>
      {children}
    </Tag>
  );
}

/** Optional English, shown only when the learner enabled it in settings. */
export function EnglishHint({ children, className }: { children?: string; className?: string }) {
  const { showEnglish } = usePrefs();
  if (!showEnglish || !children) return null;
  return (
    <p dir="ltr" lang="en" className={cn("text-sm text-muted-foreground italic", className)}>
      {children}
    </p>
  );
}

export function RegisterBadge({ register }: { register: "fusha" | "saudi" | "both" }) {
  const map = {
    saudi: { label: "🟢 সৌদি কথ্য", cls: "bg-accent text-accent-foreground" },
    fusha: { label: "🔵 ফুসহা", cls: "bg-secondary text-secondary-foreground" },
    both: { label: "⚪ ফুসহা ও সৌদি", cls: "bg-muted text-muted-foreground" },
  }[register];
  return <span className={cn("inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium", map.cls)}>{map.label}</span>;
}
