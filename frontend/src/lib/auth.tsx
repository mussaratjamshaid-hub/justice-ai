import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, onApiError, tokenStore } from "./api";
import type { User } from "./types";

interface AuthCtx {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
  refresh: () => Promise<void>;
  setUser: (u: User) => void;
}

const Ctx = createContext<AuthCtx>(null as unknown as AuthCtx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null);
      return;
    }
    try {
      setUser(await api.get<User>("/api/auth/me"));
    } catch {
      tokenStore.clear();
      setUser(null);
    }
  }, []);

  useEffect(() => {
    refresh().finally(() => setLoading(false));
    return onApiError((e) => {
      if (e.status === 401 && tokenStore.get()) {
        tokenStore.clear();
        setUser(null);
      }
    });
  }, [refresh]);

  const login = async (email: string, password: string) => {
    const r = await api.post<{ access_token: string; user: User }>("/api/auth/login", { email, password });
    tokenStore.set(r.access_token);
    setUser(r.user);
    return r.user;
  };
  const logout = () => {
    tokenStore.clear();
    setUser(null);
  };
  return <Ctx.Provider value={{ user, loading, login, logout, refresh, setUser }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);

export const homeFor = (role?: string) =>
  role === "administrator" ? "/app/admin" : role === "complaint_officer" ? "/app/officer" : role === "legal_professional" ? "/app/professional" : "/app";
