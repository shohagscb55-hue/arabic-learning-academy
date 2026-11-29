"use client";

import { FileImage, Trash2, Upload } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, backendFileUrl, del, errorMessage, useApi, type Paginated } from "@/lib/api";

type Upload = { id: number; lesson: number; file_url: string; page_number: number | null; note_bn: string; created_at: string };

/** Private uploads of the learner's own (legally obtained) textbook pages. */
export function PageUploads({ lesson }: { lesson: number }) {
  const { data, mutate } = useApi<Paginated<Upload>>(`curriculum/page-uploads/?lesson=${lesson}`);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    fd.set("lesson", String(lesson));
    fd.set("ownership_confirmed", fd.get("ownership_confirmed") ? "true" : "false");
    setBusy(true);
    try {
      await api("curriculum/page-uploads/", { method: "POST", body: fd });
      toast.success("পাতা আপলোড হয়েছে।");
      form.reset();
      void mutate();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">📖 আমার বইয়ের পাতা</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <form onSubmit={submit} className="space-y-2">
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input type="file" name="image" accept="image/jpeg,image/png,image/webp,application/pdf" required />
            <Input type="number" name="page_number" min={1} placeholder="পৃষ্ঠা নং" className="sm:w-32" />
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" name="ownership_confirmed" required className="mt-1" />
            আমি নিশ্চিত করছি যে এই বইটি আমি বৈধভাবে কিনেছি/পেয়েছি এবং শুধু নিজের পড়ার জন্য আপলোড করছি।
          </label>
          <Button type="submit" size="sm" disabled={busy}><Upload /> আপলোড</Button>
        </form>
        <div className="grid gap-2 sm:grid-cols-2">
          {data?.results.map((u) => (
            <div key={u.id} className="flex items-center justify-between gap-2 rounded-lg border p-2">
              <a href={backendFileUrl(u.file_url)} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 text-sm text-emerald underline">
                <FileImage className="size-4" /> পৃষ্ঠা {u.page_number ?? "—"}
              </a>
              <Button variant="ghost" size="icon-sm" aria-label="মুছুন" onClick={async () => { await del(`curriculum/page-uploads/${u.id}/`); void mutate(); }}>
                <Trash2 />
              </Button>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
