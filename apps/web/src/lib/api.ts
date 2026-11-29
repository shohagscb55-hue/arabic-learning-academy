"use client";

import useSWR, { type SWRConfiguration } from "swr";

/** Error carrying the Bengali message the backend sends in `message_bn`. */
export class ApiError extends Error {
  status: number;
  data: Record<string, unknown>;
  constructor(status: number, data: Record<string, unknown>) {
    super(typeof data?.message_bn === "string" ? data.message_bn : `HTTP ${status}`);
    this.status = status;
    this.data = data;
  }
  /** First readable field error, for showing under a form. */
  get fieldMessage(): string {
    for (const [k, v] of Object.entries(this.data || {})) {
      if (k === "message_bn" || k === "detail") continue;
      if (Array.isArray(v) && typeof v[0] === "string") return v[0];
      if (typeof v === "string") return v;
    }
    return this.message;
  }
}

function toUrl(path: string) {
  const clean = path.replace(/^\/+/, "").replace(/^api\/backend\//, "").replace(/^api\//, "");
  return `/api/backend/${clean}`;
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const res = await fetch(toUrl(path), {
    ...rest,
    headers: json !== undefined ? { "Content-Type": "application/json", ...headers } : headers,
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });
  if (res.status === 401 && typeof window !== "undefined") {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    // Full navigation on purpose: it also drops every cached response from the expired session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/login?next=${next}`);
  }
  if (res.status === 204 || res.status === 205) return undefined as T;
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) throw new ApiError(res.status, typeof data === "object" ? data : { message_bn: String(data) });
  return data as T;
}

export const post = <T = unknown>(path: string, json?: unknown) => api<T>(path, { method: "POST", json: json ?? {} });
export const patch = <T = unknown>(path: string, json: unknown) => api<T>(path, { method: "PATCH", json });
export const del = (path: string) => api(path, { method: "DELETE" });

export function useApi<T>(path: string | null, config?: SWRConfiguration<T, ApiError>) {
  return useSWR<T, ApiError>(path, (p: string) => api<T>(p), { revalidateOnFocus: false, ...config });
}

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.fieldMessage || e.message;
  return "একটি সমস্যা হয়েছে। আবার চেষ্টা করুন।";
}

/** Converts a backend-relative file URL (/api/...) to the authenticated proxy path. */
export function backendFileUrl(path: string) {
  return toUrl(path);
}
