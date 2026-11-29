import "server-only";

import { cookies } from "next/headers";
import type { NextResponse } from "next/server";

/** Django API base URL — server-side only, never sent to the browser. */
export const BACKEND_URL = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

/** Same shape as the Django API errors: {error: {code, message, message_bn}}. */
export function errorJson(code: string, status: number, message_bn: string) {
  return Response.json({ error: { code, message: code, message_bn } }, { status });
}

export const ACCESS_COOKIE = "ala_access";
export const REFRESH_COOKIE = "ala_refresh";
const ACCESS_MAX_AGE = Number(process.env.JWT_ACCESS_MINUTES || 30) * 60;
const REFRESH_MAX_AGE = Number(process.env.JWT_REFRESH_DAYS || 7) * 24 * 3600;
const secure = process.env.NODE_ENV === "production" && process.env.COOKIE_INSECURE !== "1";

export type Tokens = { access: string; refresh?: string };

export function setTokenCookies(res: NextResponse, tokens: Tokens) {
  const base = { httpOnly: true, secure, sameSite: "lax" as const, path: "/" };
  // Expire the access cookie a little early so we refresh before Django rejects it.
  res.cookies.set(ACCESS_COOKIE, tokens.access, { ...base, maxAge: Math.max(ACCESS_MAX_AGE - 60, 60) });
  if (tokens.refresh) res.cookies.set(REFRESH_COOKIE, tokens.refresh, { ...base, maxAge: REFRESH_MAX_AGE });
}

export function clearTokenCookies(res: NextResponse) {
  res.cookies.delete(ACCESS_COOKIE);
  res.cookies.delete(REFRESH_COOKIE);
}

export async function readTokens() {
  const store = await cookies();
  return { access: store.get(ACCESS_COOKIE)?.value, refresh: store.get(REFRESH_COOKIE)?.value };
}

/**
 * Refresh tokens rotate (the old refresh token is blacklisted after use), so parallel requests
 * must share one refresh call. Results are kept briefly so late arrivals reuse the new pair.
 */
const inflight = new Map<string, { promise: Promise<Tokens | null>; at: number }>();
const REUSE_MS = 30_000;

export function refreshTokens(refresh: string): Promise<Tokens | null> {
  const now = Date.now();
  for (const [k, v] of inflight) if (now - v.at > REUSE_MS) inflight.delete(k);
  const cached = inflight.get(refresh);
  if (cached) return cached.promise;
  const promise = (async () => {
    try {
      const r = await fetch(`${BACKEND_URL}/api/v1/auth/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh }),
        cache: "no-store",
      });
      if (!r.ok) return null;
      const data = (await r.json()) as Tokens;
      return { access: data.access, refresh: data.refresh ?? refresh };
    } catch {
      return null;
    }
  })();
  inflight.set(refresh, { promise, at: now });
  return promise;
}
