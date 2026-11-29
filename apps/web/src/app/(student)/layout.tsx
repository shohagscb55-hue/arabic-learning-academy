import type { Metadata, Viewport } from "next";

import { Providers } from "@/components/providers";
import { fontVariables } from "@/lib/fonts";

import "../globals.css";

export const metadata: Metadata = {
  title: { default: "আরবি একাডেমি", template: "%s · আরবি একাডেমি" },
  description: "বাংলাভাষীদের জন্য আরবি শেখা — মদিনা কোর্স, বাইনা ইয়াদাইক, সৌদি কথ্য আরবি ও AI শিক্ষক।",
  // Personal learning area: nothing here belongs in search results (public pages live under /bn, /en, /ar).
  robots: { index: false, follow: true },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#1b2a4a" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1626" },
  ],
};

/** Root layout of the signed-in student area and the sign-in pages (Bengali UI). */
export default function StudentRootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="bn" dir="ltr" suppressHydrationWarning className={`${fontVariables} h-full antialiased`}>
      <body className="min-h-full">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
