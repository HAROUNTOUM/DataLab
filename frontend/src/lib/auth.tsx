"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useSyncExternalStore, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, subscribeToken, tokenStore } from "@/lib/api";

type AuthState = "loading" | "authed" | "anon";
type AuthContextValue = {
  state: AuthState;
  login: (email: string, password: string) => Promise<void>;
  enter: (code: string, name: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

const tokenSnapshot = (): AuthState => (tokenStore.get() ? "authed" : "anon");
const serverSnapshot = (): AuthState => "loading";

export function AuthProvider({ children }: { children: ReactNode }) {
  const state = useSyncExternalStore(subscribeToken, tokenSnapshot, serverSnapshot);
  const queryClient = useQueryClient();

  // A cleared token (logout, expiry, a 401) drops every cached response from the previous account.
  // Only on a real sign-out (authed to anon): the first "anon" on page load must not wipe freshly loaded data.
  const previous = useRef<AuthState>(state);
  useEffect(() => {
    if (previous.current === "authed" && state === "anon") queryClient.clear();
    previous.current = state;
  }, [state, queryClient]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await api.post<{ access_token: string }>("/api/auth/login", { email, password });
    tokenStore.set(data.access_token);
  }, []);

  // Players have no account: a team's session code and a display name are the whole login.
  const enter = useCallback(async (code: string, name: string) => {
    const data = await api.post<{ access_token: string }>("/api/play/enter", { code, name });
    tokenStore.set(data.access_token);
  }, []);

  const logout = useCallback(() => tokenStore.clear(), []);

  const value = useMemo(() => ({ state, login, enter, logout }), [state, login, enter, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
