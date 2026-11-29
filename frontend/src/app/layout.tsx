import type { Metadata, Viewport } from "next";
import { Hind_Siliguri, Noto_Naskh_Arabic } from "next/font/google";

import { Providers } from "@/components/providers";

import "./globals.css";

const bengali = Hind_Siliguri({
  variable: "--font-bengali",
  subsets: ["bengali", "latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

const naskh = Noto_Naskh_Arabic({
  variable: "--font-naskh",
  subsets: ["arabic"],
  weight: ["400", "500", "700"],
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "আরবি একাডেমি", template: "%s · আরবি একাডেমি" },
  description: "বাংলাভাষীদের জন্য আরবি শেখা — মদিনা কোর্স, বাইনা ইয়াদাইক, সৌদি কথ্য আরবি ও AI শিক্ষক।",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#1b2a4a" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1626" },
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="bn" dir="ltr" suppressHydrationWarning className={`${bengali.variable} ${naskh.variable} h-full antialiased`}>
      <body className="min-h-full">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
