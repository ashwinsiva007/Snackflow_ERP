"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "./api";
import type { AuthUser, UserRole } from "./types";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<AuthUser>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const USER_CACHE_KEY = "snackflow_user_cache";

export function roleHomePath(role: UserRole): string {
  switch (role) {
    case "salesman":
      return "/salesman/new-order";
    case "admin":
      return "/admin/orders";
    case "production":
      return "/production/runs";
    case "accountant":
      return "/reports";
    case "owner":
      return "/owner";
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      const token = getStoredToken();
      if (!token) {
        if (active) setLoading(false);
        return;
      }
      try {
        const me = await api.me();
        localStorage.setItem(USER_CACHE_KEY, JSON.stringify(me));
        if (active) setUser(me);
      } catch {
        // Offline PWA fallback: allow cached identity if token exists and network failed
        if (typeof navigator !== "undefined" && !navigator.onLine) {
          const cached = localStorage.getItem(USER_CACHE_KEY);
          if (cached && active) {
            setUser(JSON.parse(cached) as AuthUser);
          }
        } else {
          setStoredToken(null);
          localStorage.removeItem(USER_CACHE_KEY);
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    bootstrap();
    return () => {
      active = false;
    };
  }, []);

  async function login(username: string, password: string): Promise<AuthUser> {
    const res = await api.login(username, password);
    setStoredToken(res.access_token);
    const me = await api.me();
    localStorage.setItem(USER_CACHE_KEY, JSON.stringify(me));
    setUser(me);
    return me;
  }

  function logout() {
    setStoredToken(null);
    localStorage.removeItem(USER_CACHE_KEY);
    setUser(null);
    window.location.href = "/login";
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
