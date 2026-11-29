import type { Metadata } from "next";
import Link from "next/link";

import { fontVariables } from "@/lib/fonts";

import "./globals.css";

export const metadata: Metadata = { title: "404 · আরবি একাডেমি" };

/** URLs that match no route at all (the app has two root layouts, so there is no single not-found page). */
export default function GlobalNotFound() {
  return (
    <html lang="bn" className={`${fontVariables} h-full antialiased`}>
      <body className="flex min-h-full items-center justify-center p-6">
        <main className="max-w-md space-y-4 text-center">
          <h1 className="text-3xl font-bold">পাতাটি পাওয়া যায়নি</h1>
          <p lang="en" className="text-muted-foreground">Page not found · الصفحة غير موجودة</p>
          <nav className="flex justify-center gap-4 underline">
            <Link href="/bn">বাংলা</Link>
            <Link href="/en">English</Link>
            <Link href="/ar" lang="ar">العربية</Link>
          </nav>
        </main>
      </body>
    </html>
  );
}
