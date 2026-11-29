"use client";

import useSWR, { type SWRConfiguration } from "swr";

/** The API's error envelope: {error: {code, message, message_bn, fields?, retry_after?}}. */
export type ApiErrorBody = {
  code: string;
  message: string;
  message_bn: string;
  fields?: Record<string, string[]>;
  retry_after?: number;
  [extra: string]: unknown;
};

/** Error carrying the Bengali message and stable code the backend sends. */
export class ApiError extends Error {
  status: number;
  body: ApiErrorBody;
  constructor(status: number, data: unknown) {
    const body = (data as { error?: ApiErrorBody })?.error ?? {
      code: "unknown_error", message: `HTTP ${status}`, message_bn: "একটি সমস্যা হয়েছে। আবার চেষ্টা করুন।",
    };
    super(body.message_bn || body.message);
    this.status = status;
    this.body = body;
  }
  get code() {
    return this.body.code;
  }
  get fields() {
    return this.body.fields ?? {};
  }
  /** First field error (already Bengali for our own validators), else the general message. */
  get fieldMessage(): string {
    const first = Object.values(this.fields)[0];
    return (Array.isArray(first) && first[0]) || this.message;
  }
}

function toUrl(path: string) {
  // Accepts "lessons/1/", "/api/v1/lessons/1/" (URLs returned by the API) or "api/backend/...".
  const clean = path.replace(/^\/+/, "").replace(/^api\/backend\//, "").replace(/^api\/v1\//, "").replace(/^api\//, "");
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
  if (!res.ok) throw new ApiError(res.status, data);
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
