import AsyncStorage from "@react-native-async-storage/async-storage";

import { ApiError, get, request, setSignedOutHandler } from "@/lib/api";
import { tokens } from "@/lib/tokens";

type Reply = { status: number; body?: unknown; headers?: Record<string, string> };

function reply({ status, body, headers = {} }: Reply) {
  return {
    status, ok: status >= 200 && status < 300,
    headers: { get: (k: string) => headers[k.toLowerCase()] ?? null },
    text: async () => (body === undefined ? "" : JSON.stringify(body)),
  };
}

let calls: { url: string; init: RequestInit }[] = [];
function serve(...replies: (Reply | Error)[]) {
  calls = [];
  globalThis.fetch = jest.fn(async (url: string, init: RequestInit) => {
    calls.push({ url, init });
    const next = replies.shift();
    if (!next) throw new Error("unexpected request " + url);
    if (next instanceof Error) throw next;
    return reply(next);
  }) as unknown as typeof fetch;
}

const header = (i: number, name: string) => (calls[i].init.headers as Record<string, string>)[name];

beforeEach(async () => {
  await AsyncStorage.clear();
  await tokens.set("access-1", "refresh-1");
});

it("sends the bearer token and Bengali language", async () => {
  serve({ status: 200, body: { id: 1 } });
  await request("users/me/");
  expect(calls[0].url).toMatch(/\/api\/v1\/users\/me\/$/);
  expect(header(0, "Authorization")).toBe("Bearer access-1");
  expect(header(0, "Accept-Language")).toBe("bn");
});

it("refreshes once on 401, stores the rotated refresh token and retries", async () => {
  serve({ status: 401, body: { error: { code: "not_authenticated" } } },
        { status: 200, body: { access: "access-2", refresh: "refresh-2" } },
        { status: 200, body: { ok: true } });
  expect(await request("users/me/")).toEqual({ ok: true });
  expect(calls[1].url).toMatch(/auth\/refresh\/$/);
  expect(JSON.parse(String(calls[1].init.body))).toEqual({ refresh: "refresh-1" });
  expect(header(2, "Authorization")).toBe("Bearer access-2");
  expect(await tokens.getRefresh()).toBe("refresh-2");
});

it("signs out when the refresh token is rejected", async () => {
  const signedOut = jest.fn();
  setSignedOutHandler(signedOut);
  serve({ status: 401, body: {} }, { status: 401, body: {} });
  await expect(request("users/me/")).rejects.toBeInstanceOf(ApiError);
  expect(signedOut).toHaveBeenCalled();
  expect(await tokens.getAccess()).toBeNull();
});

it("exposes the error envelope in Bengali", async () => {
  serve({ status: 400, body: { error: { code: "validation_error", message_bn: "ইমেইল দিন।", fields: { email: ["ইমেইল দিন।"] } } } });
  const err = (await request("auth/register/", { method: "POST", json: {} }).catch((e) => e)) as ApiError;
  expect([err.code, err.messageBn, err.field("email")]).toEqual(["validation_error", "ইমেইল দিন।", "ইমেইল দিন।"]);
});

it("no network -> status 0 with a Bengali message", async () => {
  serve(new TypeError("Network request failed"));
  const err = (await request("users/me/").catch((e) => e)) as ApiError;
  expect([err.status, err.code]).toEqual([0, "network_error"]);
  expect(err.messageBn).toContain("ইন্টারনেট");
});

describe("offline cache for study content", () => {
  it("revalidates with ETag and serves the cache on 304 and when offline", async () => {
    serve({ status: 200, body: { id: 12, title_bn: "পাঠ" }, headers: { etag: '"v1"' } });
    expect((await get("lessons/12/")).data).toEqual({ id: 12, title_bn: "পাঠ" });

    serve({ status: 304 });
    const second = await get("lessons/12/");
    expect(header(0, "If-None-Match")).toBe('"v1"');
    expect(second).toEqual({ data: { id: 12, title_bn: "পাঠ" }, offline: false });

    serve(new TypeError("Network request failed"));
    expect(await get("lessons/12/")).toEqual({ data: { id: 12, title_bn: "পাঠ" }, offline: true });
  });

  it("does not cache other endpoints", async () => {
    serve({ status: 200, body: { secret: 1 }, headers: { etag: '"x"' } });
    await get("ai/usage/");
    serve(new TypeError("Network request failed"));
    await expect(get("ai/usage/")).rejects.toMatchObject({ status: 0 });
  });
});
