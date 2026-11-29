"use client";

import { ThemeProvider } from "next-themes";
import { createContext, useContext, type ReactNode } from "react";

import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { useApi } from "@/lib/api";
import type { User } from "@/lib/types";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem disableTransitionOnChange>
      <TooltipProvider>
        {children}
        <Toaster richColors position="top-center" />
      </TooltipProvider>
    </ThemeProvider>
  );
}

type UserCtx = { user: User | undefined; isLoading: boolean; mutate: () => void };
const Ctx = createContext<UserCtx>({ user: undefined, isLoading: true, mutate: () => undefined });

export function UserProvider({ children }: { children: ReactNode }) {
  const { data, isLoading, mutate } = useApi<User>("users/me/");
  return <Ctx.Provider value={{ user: data, isLoading, mutate: () => void mutate() }}>{children}</Ctx.Provider>;
}

export const useUser = () => useContext(Ctx);

/** Speech rate and display preferences from the learner profile, with safe defaults. */
export function usePrefs() {
  const { user } = useUser();
  return {
    speechRate: user?.profile.speech_rate ?? 0.8,
    showEnglish: user?.profile.show_english ?? false,
    showHarakat: user?.profile.show_harakat ?? true,
  };
}
