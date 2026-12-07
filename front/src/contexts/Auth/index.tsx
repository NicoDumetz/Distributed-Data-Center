// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import { useQueryClient } from "@tanstack/react-query";
import type { PropsWithChildren } from "react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { Auth } from "~/api";
import { onUnauthorized } from "~/helpers/Api";
import { clearSession, readSession, writeSession } from "~/helpers/Session";
import type { Account } from "~/types/api";

type AuthStatus = "loading" | "authenticated" | "anonymous";

interface AuthContextValue {
  status: AuthStatus;
  user: Account | null;
  isAdmin: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: PropsWithChildren) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<Account | null>(null);
  const [status, setStatus] = useState<AuthStatus>(() => (readSession() ? "loading" : "anonymous"));

  const logout = useCallback(() => {
    clearSession();
    setUser(null);
    setStatus("anonymous");
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => onUnauthorized(logout), [logout]);

  useEffect(() => {
    if (status !== "loading") {
      return;
    }
    let cancelled = false;
    Auth.me()
      .then((profile) => {
        if (!cancelled) {
          setUser(profile);
          setStatus("authenticated");
        }
      })
      .catch(() => {
        if (!cancelled) {
          logout();
        }
      });
    return () => {
      cancelled = true;
    };
  }, [logout, status]);

  useEffect(() => {
    const session = readSession();
    if (status !== "authenticated" || !session) {
      return;
    }
    const timer = window.setTimeout(logout, Math.max(session.expiresAt - Date.now(), 0));
    return () => window.clearTimeout(timer);
  }, [logout, status]);

  const login = useCallback(async (username: string, password: string) => {
    const token = await Auth.login(username, password);
    writeSession({ token: token.access_token, expiresAt: Date.now() + token.expires_in * 1000 });
    try {
      const profile = await Auth.me();
      setUser(profile);
      setStatus("authenticated");
    } catch (error) {
      clearSession();
      throw error;
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ status, user, isAdmin: user?.role === "ADMIN", login, logout }),
    [login, logout, status, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
