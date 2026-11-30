"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { useUser } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage, post } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { cn } from "@/lib/utils";

export type CmsItem = components["schemas"]["CmsItem"];
export type CmsList = components["schemas"]["CmsItemList"];

export const AUTHOR_ROLES = ["super_admin", "admin", "content_manager", "teacher"];
export const TYPES: [string, string][] = [["lesson", "পাঠ"], ["expression", "সৌদি বাক্য"], ["dialogue", "কথোপকথন"],
  ["culture", "সংস্কৃতি"], ["course", "কোর্স"]];
export const STATUS_BN: Record<string, string> = { draft: "খসড়া", in_review: "পর্যালোচনায়", published: "প্রকাশিত", archived: "আর্কাইভ" };
export const ACTION_BN: Record<string, string> = {
  submit: "পর্যালোচনায় পাঠান", approve: "অনুমোদন ও প্রকাশ", publish: "সরাসরি প্রকাশ", reject: "ফেরত পাঠান",
  archive: "আর্কাইভ", reopen: "খসড়ায় ফেরান",
};

export function useIsAuthor() {
  const { user, isLoading } = useUser();
  return { isAuthor: !!user && (user.is_staff || user.roles.some((r) => AUTHOR_ROLES.includes(r))), isLoading, user };
}

export function StatusBadge({ status }: { status: string }) {
  const cls = { draft: "bg-muted", in_review: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
                published: "bg-accent text-accent-foreground", archived: "bg-secondary" }[status] ?? "bg-muted";
  return <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-medium", cls)}>{STATUS_BN[status] ?? status}</span>;
}

/** Workflow buttons for one item; "reject" asks for a note. */
export function Actions({ item, onDone }: { item: CmsItem; onDone: () => void }) {
  const [rejecting, setRejecting] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action: string) {
    setBusy(true);
    try {
      await post(`cms/content/${item.type}/${item.id}/transition/`, { action, note });
      toast.success(ACTION_BN[action] + " — সম্পন্ন");
      setRejecting(false);
      setNote("");
      onDone();
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  if (rejecting) {
    return (
      <div className="space-y-2">
        <Textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="কী ঠিক করতে হবে লিখুন" rows={2} />
        <div className="flex gap-2">
          <Button size="sm" variant="destructive" disabled={busy || !note.trim()} onClick={() => run("reject")}>ফেরত পাঠান</Button>
          <Button size="sm" variant="ghost" onClick={() => setRejecting(false)}>বাতিল</Button>
        </div>
      </div>
    );
  }
  return (
    <div className="flex flex-wrap gap-2">
      {item.allowed_actions.map((a) => (
        <Button key={a} size="sm" variant={a === "approve" || a === "publish" ? "default" : "outline"} disabled={busy}
                onClick={() => (a === "reject" ? setRejecting(true) : run(a))}>
          {ACTION_BN[a] ?? a}
        </Button>
      ))}
      <Link href={`/cms/${item.type}/${item.id}`} className="inline-flex items-center px-2 text-sm text-emerald underline">প্রিভিউ</Link>
    </div>
  );
}
