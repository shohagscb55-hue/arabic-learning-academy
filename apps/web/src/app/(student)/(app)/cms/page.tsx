"use client";

import { ExternalLink } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { EmptyState, ErrorState, LoadingState, PageHeader } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useApi } from "@/lib/api";
import { bnNum } from "@/lib/labels";
import { cn } from "@/lib/utils";

import { Actions, STATUS_BN, StatusBadge, TYPES, useIsAuthor, type CmsList } from "./cms-shared";

type Dashboard = {
  content: Record<string, { label: string } & Record<string, number>>;
  review_queue: number;
  legal_topics_to_check: { slug: string; title: string; status: string }[];
  tts_jobs: Record<string, number>;
  users?: { total: number; new_7_days: number; active_today: number; app_installs: number };
  ai_month_cost_usd?: string;
};

export default function CmsPage() {
  const { isAuthor, isLoading: userLoading, user } = useIsAuthor();
  const [type, setType] = useState("");
  const [status, setStatus] = useState("in_review");
  const [q, setQ] = useState("");
  const params = new URLSearchParams({ status });
  if (type) params.set("type", type);
  if (q.trim()) params.set("q", q.trim());
  const dash = useApi<Dashboard>(isAuthor ? "cms/dashboard/" : null);
  const list = useApi<CmsList>(isAuthor ? `cms/content/?${params}` : null);

  if (userLoading) return <LoadingState />;
  if (!isAuthor) return <EmptyState title="এই অংশ শুধু শিক্ষক ও কনটেন্ট টিমের জন্য।" />;
  const canPublish = user!.is_staff && !(user!.roles.length === 1 && user!.roles[0] === "teacher");

  return (
    <div className="space-y-6">
      <PageHeader title="কনটেন্ট প্যানেল" description={canPublish ? "পর্যালোচনা, অনুমোদন ও প্রকাশ।" : "খসড়া লিখুন ও পর্যালোচনায় পাঠান — প্রকাশ করেন কনটেন্ট ম্যানেজার।"}
        actions={<a href="/admin/" target="_blank" rel="noreferrer" className={buttonVariants({ variant: "outline", size: "sm" })}>
          সম্পাদনা (Django অ্যাডমিন) <ExternalLink className="size-3.5" /></a>} />

      {dash.data && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="পর্যালোচনার অপেক্ষায়" value={bnNum(dash.data.review_queue)} />
          <Stat label="যাচাই বাকি আইনি বিষয়" value={bnNum(dash.data.legal_topics_to_check.length)} />
          <Stat label="TTS সারিতে" value={bnNum(dash.data.tts_jobs.queued ?? 0)} hint={dash.data.tts_jobs.failed ? `ব্যর্থ ${bnNum(dash.data.tts_jobs.failed)}` : undefined} />
          {dash.data.users ? (
            <Stat label="শিক্ষার্থী (আজ সক্রিয়)" value={`${bnNum(dash.data.users.total)} (${bnNum(dash.data.users.active_today)})`}
                  hint={`এ মাসে AI খরচ ≈ $${dash.data.ai_month_cost_usd}`} />
          ) : null}
        </div>
      )}

      {dash.data && (
        <Card>
          <CardHeader><CardTitle>কনটেন্টের অবস্থা</CardTitle></CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-muted-foreground"><th className="py-1 text-start">ধরন</th>
                {Object.entries(STATUS_BN).map(([k, v]) => <th key={k} className="text-end">{v}</th>)}</tr></thead>
              <tbody>
                {Object.entries(dash.data.content).map(([k, c]) => (
                  <tr key={k} className="border-t">
                    <td className="py-1.5">{c.label}</td>
                    {Object.keys(STATUS_BN).map((s) => <td key={s} className="text-end">{bnNum(c[s] ?? 0)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <section className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {Object.entries(STATUS_BN).map(([k, v]) => (
            <button key={k} onClick={() => setStatus(k)} aria-pressed={status === k}
                    className={cn("rounded-full border px-3 py-1 text-sm", status === k ? "bg-primary text-primary-foreground" : "bg-card")}>{v}</button>
          ))}
          <select value={type} onChange={(e) => setType(e.target.value)} className="h-8 rounded-lg border bg-background px-2 text-sm" aria-label="ধরন">
            <option value="">সব ধরন</option>
            {TYPES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="খুঁজুন" className="h-8 w-48" dir="auto" />
        </div>
        {list.isLoading ? <LoadingState /> : list.error ? <ErrorState error={list.error} onRetry={() => list.mutate()} /> :
          !list.data?.results.length ? <EmptyState title="এখানে কিছু নেই।" /> : (
            <ul className="divide-y rounded-xl border bg-card">
              {list.data.results.map((item) => (
                <li key={`${item.type}-${item.id}`} className="space-y-2 p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs text-muted-foreground">{item.type_label}</span>
                    <StatusBadge status={item.status} />
                    <Link href={`/cms/${item.type}/${item.id}`} dir="auto" className="font-medium hover:underline">{item.title}</Link>
                  </div>
                  {item.last_action && (
                    <p className="text-xs text-muted-foreground">
                      শেষ: {item.last_action.action} · {item.last_action.by} · {new Date(item.last_action.at).toLocaleString("bn-BD")}
                      {item.last_action.note && <> — “{item.last_action.note}”</>}
                    </p>
                  )}
                  <Actions item={item} onDone={() => { void list.mutate(); void dash.mutate(); }} />
                </li>
              ))}
            </ul>
          )}
      </section>
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card size="sm"><CardContent>
      <p className="text-2xl font-bold">{value}</p>
      <p className="text-sm text-muted-foreground">{label}</p>
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </CardContent></Card>
  );
}
