import { timingSafeEqual } from "node:crypto";

import { revalidateTag } from "next/cache";

import { CONTENT_TAG } from "@/lib/public-api";
import { errorJson } from "@/lib/server/session";

/** Django calls this after content changes (core/revalidate.py); the public pages refresh on their next visit. */
export async function POST(request: Request) {
  const secret = process.env.REVALIDATE_SECRET ?? "";
  const given = request.headers.get("x-revalidate-secret") ?? "";
  const ok = secret.length >= 16 && given.length === secret.length && timingSafeEqual(Buffer.from(given), Buffer.from(secret));
  if (!ok) return errorJson("permission_denied", 403, "অনুমতি নেই।");
  revalidateTag(CONTENT_TAG, "max");
  return Response.json({ revalidated: true });
}
