import { NextRequest, NextResponse } from "next/server";

/**
 * Public pronunciation audio, fetched from Django at request time.
 * (A next.config rewrite would freeze BACKEND_URL at build time.) In production Nginx serves
 * /media/audio/ straight from disk, so this route is the development / fallback path.
 */
const BACKEND_URL = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

export async function GET(req: NextRequest, ctx: RouteContext<"/media/audio/[...path]">) {
  const { path } = await ctx.params;
  if (!path?.length || path.some((p) => p === ".." || p === "." || p.includes("\\"))) {
    return new NextResponse(null, { status: 400 });
  }
  const headers = new Headers();
  const range = req.headers.get("range");
  if (range) headers.set("Range", range);

  let upstream: Response;
  try {
    upstream = await fetch(`${BACKEND_URL}/media/audio/${path.map(encodeURIComponent).join("/")}`, { headers, cache: "no-store" });
  } catch {
    return new NextResponse(null, { status: 502 });
  }
  if (!upstream.ok) return new NextResponse(null, { status: upstream.status === 404 ? 404 : 502 });

  const res = new NextResponse(upstream.body, { status: upstream.status });
  for (const h of ["content-type", "content-length", "content-range", "accept-ranges", "last-modified", "etag"]) {
    const v = upstream.headers.get(h);
    if (v) res.headers.set(h, v);
  }
  res.headers.set("Cache-Control", "public, max-age=604800");
  return res;
}
