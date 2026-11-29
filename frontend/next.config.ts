import type { NextConfig } from "next";

const BACKEND_URL = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Microphone is needed for speaking practice; camera/geolocation are not.
  { key: "Permissions-Policy", value: "microphone=(self), camera=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // API paths mirror Django's trailing slashes; don't 308-redirect them.
  skipTrailingSlashRedirect: true,
  turbopack: {
    // Tailwind CSS v4 via its Turbopack loader (set up by create-next-app).
    rules: { "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" } },
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  async rewrites() {
    // Recorded pronunciation audio is public media served by Django (or Nginx in production).
    return [{ source: "/media/audio/:path*", destination: `${BACKEND_URL}/media/audio/:path*` }];
  },
};

export default nextConfig;
