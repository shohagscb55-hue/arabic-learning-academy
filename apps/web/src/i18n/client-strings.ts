import type { Locale } from "./config";

/** The few strings needed by Client Components (error boundary), kept out of the server-only dictionaries. */
export const errorStrings: Record<Locale, { title: string; body: string; retry: string }> = {
  bn: { title: "কনটেন্ট এই মুহূর্তে লোড করা যাচ্ছে না", body: "একটু পরে আবার চেষ্টা করুন।", retry: "আবার চেষ্টা করুন" },
  en: { title: "Content can't be loaded right now", body: "Please try again in a moment.", retry: "Try again" },
  ar: { title: "تعذّر تحميل المحتوى الآن", body: "يرجى المحاولة بعد قليل.", retry: "حاول مرة أخرى" },
};
