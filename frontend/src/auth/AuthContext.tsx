import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, refreshAccessToken, tokenStore } from "../api/client";
import type { Me, TokenPair } from "../api/types";

interface AuthState {
  user: Me | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshMe: () => Promise<void>;
  can: (permission: string) => boolean;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  async function refreshMe() {
    if (!tokenStore.access) {
      setUser(null);
      return;
    }
    try {
      const { data } = await api.get<Me>("/me");
      setUser(data);
    } catch {
      setUser(null);
    }
  }

  useEffect(() => {
    refreshMe().finally(() => setLoading(false));
  }, []);

  // Sesión por inactividad: mientras hay actividad del usuario, renovamos el
  // token; si pasan 30 min sin tocar nada, cerramos sesión. No hay tokens
  // largos vivos: en uso activo se renueva, inactivo caduca solo.
  useEffect(() => {
    if (!user) return;
    const IDLE_MS = 30 * 60 * 1000;
    const REFRESH_MS = 20 * 60 * 1000;
    let lastActivity = Date.now();
    let lastRefresh = Date.now();
    const mark = () => {
      lastActivity = Date.now();
    };
    const events = ["mousemove", "keydown", "mousedown", "scroll", "touchstart"];
    events.forEach((e) => window.addEventListener(e, mark, { passive: true }));
    const id = window.setInterval(async () => {
      const now = Date.now();
      if (now - lastActivity > IDLE_MS) {
        logout();
        return;
      }
      if (now - lastRefresh > REFRESH_MS) {
        const t = await refreshAccessToken();
        if (t) lastRefresh = now;
      }
    }, 60 * 1000);
    return () => {
      window.clearInterval(id);
      events.forEach((e) => window.removeEventListener(e, mark));
    };
  }, [user]); // eslint-disable-line react-hooks/exhaustive-deps

  async function login(email: string, password: string) {
    const { data } = await api.post<TokenPair>("/auth/login", { email, password });
    tokenStore.set(data.access_token, data.refresh_token);
    await refreshMe();
  }

  function logout() {
    tokenStore.clear();
    setUser(null);
    location.href = "/login";
  }

  function can(permission: string) {
    if (!user) return false;
    if (user.is_superuser) return true;
    return user.permissions.includes(permission);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshMe, can }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return ctx;
}
