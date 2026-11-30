import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Microphone is needed for speaking practice; camera/geolocation are not.
  { key: "Permissions-Policy", value: "microphone=(self), camera=(), geolocation=()" },
  // Baseline CSP: no framing by other sites, no plugins, no <base> or form hijacking. (A script-src policy
  // needs per-request nonces for Next.js inline scripts; see docs/SECURITY_REPORT.md.)
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'" },
];

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // API paths mirror Django's trailing slashes; don't 308-redirect them.
  skipTrailingSlashRedirect: true,
  // Two root layouts (public site per language, student area) → one 404 page for unmatched URLs.
  experimental: { globalNotFound: true },
  turbopack: {
    // Tailwind CSS v4 via its Turbopack loader (set up by create-next-app).
    rules: { "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" } },
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
