/**
 * Guest mode (web.env GUEST_MODE=1, together with GUEST_ACCESS_ENABLED=1 in the backend .env): visitors are
 * signed in automatically as an anonymous guest and the sign-in / register forms are hidden. Staff can still
 * sign in at /login?staff=1 (or use /admin/). Read at request time on the server.
 */
export function guestMode() {
  return process.env.GUEST_MODE === "1";
}

const BOT_UA = /bot|crawl|spider|slurp|preview|facebookexternalhit|curl|wget|python|headless/i;

/** Crawlers and link previews never get a guest account (they would only fill the user table). */
export function isBot(userAgent: string | null) {
  return !userAgent || BOT_UA.test(userAgent);
}

/** Creates a guest account in Django; null when it fails (disabled, throttled, unreachable). */
export async function createGuest(forwardedFor: string | null): Promise<{ access: string; refresh: string } | null> {
  const backend = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
  try {
    const r = await fetch(`${backend}/api/v1/auth/guest/`, {
      method: "POST",
      headers: { "X-Forwarded-For": forwardedFor ?? "" },
      cache: "no-store",
    });
    if (!r.ok) return null;
    const data = await r.json();
    return { access: data.access, refresh: data.refresh };
  } catch {
    return null;
  }
}
