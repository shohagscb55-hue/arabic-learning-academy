import { NextRequest, NextResponse } from "next/server";

import { BACKEND_URL, clearTokenCookies, readTokens, refreshTokens, setTokenCookies, type Tokens } from "@/lib/server/session";

/**
 * Same-origin proxy to the Django API. The browser never sees JWTs: they live in httpOnly
 * cookies and are attached here. On 401 the access token is refreshed once and the call retried.
 */
const PASS_REQ_HEADERS = ["content-type", "accept"];
const PASS_RES_HEADERS = ["content-type", "content-disposition", "retry-after"];

async function forward(req: NextRequest, path: string[], access: string | undefined, body: ArrayBuffer | undefined) {
  const url = `${BACKEND_URL}/api/${path.map(encodeURIComponent).join("/")}/${req.nextUrl.search}`;
  const headers = new Headers();
  for (const h of PASS_REQ_HEADERS) {
    const v = req.headers.get(h);
    if (v) headers.set(h, v);
  }
  if (access) headers.set("Authorization", `Bearer ${access}`);
  const fwd = req.headers.get("x-forwarded-for");
  if (fwd) headers.set("X-Forwarded-For", fwd);
  return fetch(url, { method: req.method, headers, body, cache: "no-store", redirect: "manual" });
}

async function handle(req: NextRequest, ctx: RouteContext<"/api/backend/[...path]">) {
  const { path } = await ctx.params;
  if (!path?.length || path.some((p) => p === ".." || p === "." || p.includes("\\"))) {
    return NextResponse.json({ detail: "Bad path" }, { status: 400 });
  }
  const body = ["GET", "HEAD"].includes(req.method) ? undefined : await req.arrayBuffer();
  let { access } = await readTokens();
  const { refresh } = await readTokens();
  let renewed: Tokens | null = null;

  if (!access && refresh) {
    renewed = await refreshTokens(refresh);
    access = renewed?.access;
  }
  let upstream: Response;
  try {
    upstream = await forward(req, path, access, body);
    if (upstream.status === 401 && refresh && !renewed) {
      renewed = await refreshTokens(refresh);
      if (renewed) upstream = await forward(req, path, renewed.access, body);
    }
  } catch {
    return NextResponse.json(
      { detail: "Backend unreachable", message_bn: "সার্ভারের সাথে যোগাযোগ করা যাচ্ছে না। একটু পরে চেষ্টা করুন।" },
      { status: 502 },
    );
  }

  const res = new NextResponse(upstream.status === 204 ? null : await upstream.arrayBuffer(), { status: upstream.status });
  for (const h of PASS_RES_HEADERS) {
    const v = upstream.headers.get(h);
    if (v) res.headers.set(h, v);
  }
  res.headers.set("Cache-Control", "no-store");
  if (renewed) setTokenCookies(res, renewed);
  if (upstream.status === 401 && refresh && !renewed) clearTokenCookies(res);
  return res;
}

export { handle as GET, handle as POST, handle as PUT, handle as PATCH, handle as DELETE };
