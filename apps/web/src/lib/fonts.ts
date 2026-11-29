import { Hind_Siliguri, Noto_Naskh_Arabic } from "next/font/google";

export const bengali = Hind_Siliguri({
  variable: "--font-bengali",
  subsets: ["bengali", "latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

export const naskh = Noto_Naskh_Arabic({
  variable: "--font-naskh",
  subsets: ["arabic"],
  weight: ["400", "500", "700"],
  display: "swap",
});

export const fontVariables = `${bengali.variable} ${naskh.variable}`;
