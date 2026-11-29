import "server-only";

import type { Locale } from "@/i18n/config";
import type { components } from "@/lib/api-schema";
import { BACKEND_URL } from "@/lib/server/session";

export type S = components["schemas"];

/** Every public page is cached (ISR) and refreshed every REVALIDATE seconds or when Django pings /api/revalidate. */
export const REVALIDATE = 300;
export const CONTENT_TAG = "content";

export class BackendUnavailable extends Error {}

/**
 * GET /api/v1/public/<path> in the given content language. 404 → null (the page calls notFound()).
 * Any other failure throws, so Next keeps serving the last good cached page instead of caching an error.
 */
export async function publicGet<T>(path: string, locale: Locale): Promise<T | null> {
  const sep = path.includes("?") ? "&" : "?";
  let r: Response;
  try {
    r = await fetch(`${BACKEND_URL}/api/v1/public/${path}${sep}lang=${locale}`, {
      headers: { Accept: "application/json", "Accept-Language": locale },
      next: { revalidate: REVALIDATE, tags: [CONTENT_TAG] },
    });
  } catch (e) {
    throw new BackendUnavailable(`backend unreachable: ${(e as Error).message}`);
  }
  if (r.status === 404) return null;
  if (!r.ok) throw new BackendUnavailable(`backend ${r.status} for ${path}`);
  return (await r.json()) as T;
}
