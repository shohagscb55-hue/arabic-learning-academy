/**
 * API client for /api/v1 (Bearer tokens).
 *
 * - Access token expired → one refresh (single-flight, rotating refresh token), then the request is retried.
 * - GET responses of content endpoints are cached with their ETag: the next request sends If-None-Match
 *   (304 = use the cache), and without network the cached copy is returned (`offline` = true).
 */
import { readCache, writeCache } from "./cache";
import { API_URL } from "./config";
import { tokens } from "./tokens";

export type ApiErrorBody = {
  error?: { code?: string; message?: string; message_bn?: string; fields?: Record<string, string[]>; retry_after?: number };
};

export class ApiError extends Error {
  constructor(public status: number, public body: ApiErrorBody | null) {
    super(body?.error?.message_bn || body?.error?.message || `HTTP ${status}`);
  }
  get code() {
    return this.body?.error?.code ?? (this.status === 0 ? "network_error" : "error");
  }
  get messageBn() {
    if (this.status === 0) return "ইন্টারনেট সংযোগ নেই। সংযোগ ফিরলে আবার চেষ্টা করুন।";
    return this.body?.error?.message_bn || "কিছু একটা ভুল হয়েছে। আবার চেষ্টা করুন।";
  }
  field(name: string) {
    return this.body?.error?.fields?.[name]?.[0];
  }
}

export type Result<T> = { data: T; offline: boolean };

/** Content that is safe and useful to keep for offline study. */
const CACHEABLE = /^(courses\/|lessons\/\d+\/|saudi\/expressions\/|culture\/topics\/|vocabulary\/saved\/|progress\/dashboard\/|typing\/(letters|lessons)\/)/;

let onSignedOut: (() => void) | null = null;
export function setSignedOutHandler(fn: () => void) {
  onSignedOut = fn;
}

let refreshing: Promise<boolean> | null = null;

async function refreshTokens(): Promise<boolean> {
  if (!refreshing) {
    refreshing = (async () => {
      const refresh = await tokens.getRefresh();
      if (!refresh) return false;
      try {
        const r = await fetch(`${API_URL}/auth/refresh/`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ refresh }),
        });
        if (!r.ok) return false;
        const data = (await parse(r)) as { access?: string; refresh?: string } | undefined;
        if (!data?.access) return false;
        await tokens.set(data.access, data.refresh ?? refresh); // refresh tokens rotate: keep the new one
        return true;
      } catch {
        return false;
      }
    })().finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}

type Options = { method?: string; json?: unknown; form?: FormData; auth?: boolean; lang?: string };

async function send(path: string, opts: Options, extraHeaders: Record<string, string> = {}): Promise<Response> {
  const headers: Record<string, string> = { Accept: "application/json", "Accept-Language": opts.lang ?? "bn", ...extraHeaders };
  if (opts.json !== undefined) headers["Content-Type"] = "application/json";
  if (opts.auth !== false) {
    const access = await tokens.getAccess();
    if (access) headers.Authorization = `Bearer ${access}`;
  }
  return fetch(`${API_URL}/${path.replace(/^\/+/, "")}`, {
    method: opts.method ?? "GET",
    headers,
    body: opts.form ?? (opts.json !== undefined ? JSON.stringify(opts.json) : undefined),
  });
}

async function parse(r: Response) {
  if (r.status === 204 || r.status === 205) return undefined;
  const text = await r.text();
  try {
    return text ? JSON.parse(text) : undefined;
  } catch {
    return text;
  }
}

/** Any request. Throws ApiError (status 0 = no network). */
export async function request<T>(path: string, opts: Options = {}): Promise<T> {
  let r: Response;
  try {
    r = await send(path, opts);
    if (r.status === 401 && opts.auth !== false && (await refreshTokens())) r = await send(path, opts);
  } catch {
    throw new ApiError(0, null);
  }
  const body = await parse(r);
  if (r.status === 401 && opts.auth !== false) {
    await tokens.clear();
    onSignedOut?.();
  }
  if (!r.ok) throw new ApiError(r.status, (body as ApiErrorBody) ?? null);
  return body as T;
}

/** GET with ETag revalidation and offline fallback for study content. */
export async function get<T>(path: string): Promise<Result<T>> {
  const key = path.replace(/^\/+/, "");
  const cacheable = CACHEABLE.test(key);
  const cached = cacheable ? await readCache<T>(key) : null;
  let r: Response;
  try {
    const headers: Record<string, string> = cached?.etag ? { "If-None-Match": cached.etag } : {};
    r = await send(key, {}, headers);
    if (r.status === 401 && (await refreshTokens())) r = await send(key, {}, headers);
  } catch {
    if (cached) return { data: cached.data, offline: true };
    throw new ApiError(0, null);
  }
  if (r.status === 304 && cached) return { data: cached.data, offline: false };
  const body = await parse(r);
  if (r.status === 401) {
    await tokens.clear();
    onSignedOut?.();
  }
  if (!r.ok) throw new ApiError(r.status, (body as ApiErrorBody) ?? null);
  if (cacheable) await writeCache(key, body, r.headers.get("etag"));
  return { data: body as T, offline: false };
}

export const post = <T>(path: string, json: unknown = {}) => request<T>(path, { method: "POST", json });
export const patch = <T>(path: string, json: unknown) => request<T>(path, { method: "PATCH", json });
export const del = (path: string) => request<void>(path, { method: "DELETE" });

export function errorText(e: unknown) {
  return e instanceof ApiError ? e.messageBn : "কিছু একটা ভুল হয়েছে।";
}
