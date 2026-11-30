import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiError, post, request, setSignedOutHandler } from "./api";
import { clearCache } from "./cache";
import { unregisterPush } from "./push";
import { tokens } from "./tokens";
import type { Session, User } from "./types";

type AuthState = {
  user: User | null;
  loading: boolean;
  signIn: (login: string, password: string) => Promise<void>;
  register: (data: { username: string; email?: string; phone?: string; password: string; display_name?: string }) => Promise<void>;
  signOut: () => Promise<void>;
  reload: () => Promise<void>;
};

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    if (!(await tokens.getRefresh())) {
      setUser(null);
      return;
    }
    try {
      setUser(await request<User>("users/me/"));
    } catch (e) {
      // Offline at start-up: stay signed in with the tokens we have; screens show cached content.
      if (e instanceof ApiError && e.status !== 0) setUser(null);
    }
  }, []);

  useEffect(() => {
    setSignedOutHandler(() => setUser(null));
    void reload().finally(() => setLoading(false));
  }, [reload]);

  const start = useCallback(async (session: Session) => {
    await tokens.set(session.access, session.refresh);
    setUser(session.user);
  }, []);

  const value = useMemo<AuthState>(() => ({
    user,
    loading,
    reload,
    signIn: async (login, password) => start(await request<Session>("auth/login/", { method: "POST", json: { login, password }, auth: false })),
    register: async (data) => start(await request<Session>("auth/register/", { method: "POST", json: data, auth: false })),
    signOut: async () => {
      const refresh = await tokens.getRefresh();
      await unregisterPush().catch(() => undefined);
      if (refresh) await post("auth/logout/", { refresh }).catch(() => undefined);
      await tokens.clear();
      await clearCache();
      setUser(null);
    },
  }), [user, loading, reload, start]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthProvider");
  return v;
}
