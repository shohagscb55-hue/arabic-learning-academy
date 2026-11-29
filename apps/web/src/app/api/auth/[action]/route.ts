import { NextRequest, NextResponse } from "next/server";

import { BACKEND_URL, clearTokenCookies, readTokens, setTokenCookies } from "@/lib/server/session";

/** POST /api/auth/login | register | logout — sets / clears httpOnly JWT cookies. */
export async function POST(req: NextRequest, ctx: RouteContext<"/api/auth/[action]">) {
  const { action } = await ctx.params;

  if (action === "logout") {
    const { refresh } = await readTokens();
    if (refresh) {
      await fetch(`${BACKEND_URL}/api/auth/logout/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh }),
      }).catch(() => undefined);
    }
    const res = NextResponse.json({ ok: true });
    clearTokenCookies(res);
    return res;
  }

  // Actions that return a session (tokens) and therefore set the httpOnly cookies here.
  const BACKEND_PATHS: Record<string, string> = { login: "login", register: "register", google: "google", otp: "otp/login" };
  const backendPath = BACKEND_PATHS[action];
  if (!backendPath) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }

  let payload: unknown;
  try {
    payload = await req.json();
  } catch {
    return NextResponse.json({ detail: "Invalid JSON" }, { status: 400 });
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${BACKEND_URL}/api/auth/${backendPath}/`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Forwarded-For": req.headers.get("x-forwarded-for") ?? "" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
  } catch {
    return NextResponse.json({ message_bn: "সার্ভারের সাথে যোগাযোগ করা যাচ্ছে না।" }, { status: 502 });
  }
  const data = await upstream.json().catch(() => ({}));
  if (!upstream.ok) {
    return NextResponse.json(data, { status: upstream.status });
  }
  const res = NextResponse.json({ ok: true, user: data.user ?? null });
  setTokenCookies(res, { access: data.access, refresh: data.refresh });
  return res;
}
