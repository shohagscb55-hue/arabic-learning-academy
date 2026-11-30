import { NextResponse, type NextRequest } from "next/server";

import { hasLocale, LOCALE_COOKIE, negotiateLocale } from "@/i18n/config";
import { setTokenCookies } from "@/lib/auth-cookies";
import { createGuest, guestMode, isBot } from "@/lib/guest";

/**
 * - `/`: signed-in learners go to their dashboard, everyone else to the public site in their language.
 * - `/bn|en|ar/...`: public website, open to everyone.
 * - Sign-in pages: open; signed-in users are sent to the dashboard.
 * - Everything else is the student area: signed-out visitors are sent to /login.
 * - Guest mode: signed-out visitors of the student area (and of /register, /login) are signed in as a guest
 *   instead; /login?staff=1 keeps the normal sign-in for staff.
 * Real authorisation happens in Django on every API call.
 */
const AUTH_PAGES = ["/login", "/register", "/forgot-password"];

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const signedIn = request.cookies.has("ala_refresh");

  if (pathname === "/") {
    if (signedIn) return NextResponse.redirect(new URL("/dashboard", request.url));
    const saved = request.cookies.get(LOCALE_COOKIE)?.value ?? "";
    const locale = hasLocale(saved) ? saved : negotiateLocale(request.headers.get("accept-language"));
    const res = NextResponse.redirect(new URL(`/${locale}`, request.url));
    res.headers.set("Vary", "Accept-Language, Cookie");
    return res;
  }

  const first = pathname.split("/")[1] ?? "";
  if (hasLocale(first)) return NextResponse.next();

  const isAuthPage = AUTH_PAGES.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  const staffLogin = pathname === "/login" && request.nextUrl.searchParams.get("staff") === "1";
  if (staffLogin) return NextResponse.next();
  if (!signedIn && guestMode()) {
    const tokens = isBot(request.headers.get("user-agent"))
      ? null
      : await createGuest(request.headers.get("x-forwarded-for"));
    if (!tokens) return NextResponse.redirect(new URL("/bn", request.url));
    // Redirect (rather than continue) so the page is rendered with the new session cookies.
    const res = NextResponse.redirect(new URL(isAuthPage ? "/dashboard" : pathname + search, request.url));
    setTokenCookies(res, tokens);
    return res;
  }
  if (!signedIn && !isAuthPage) {
    const url = new URL("/login", request.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  if (signedIn && isAuthPage) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }
  return NextResponse.next();
}

export const config = {
  // /media/audio is public pronunciation audio; sitemap/robots are for crawlers.
  matcher: ["/((?!api|media|\.well-known|_next/static|_next/image|favicon.ico|icon.svg|robots.txt|sitemap.xml|.*\.(?:png|jpg|svg|webp|ico|xml|txt)$).*)"],
};
