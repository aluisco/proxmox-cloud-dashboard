import axios from "axios";

// Base relativa: Vite proxysea /api hacia el backend (sin CORS en dev).
export const api = axios.create({ baseURL: "/api/v1" });

const TOKEN_KEY = "pcd_access_token";
const REFRESH_KEY = "pcd_refresh_token";

export const tokenStore = {
  get access() {
    return localStorage.getItem(TOKEN_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  set(access: string, refresh: string) {
    localStorage.setItem(TOKEN_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

api.interceptors.request.use((config) => {
  const token = tokenStore.access;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Refresco automático: ante un 401, intentamos renovar con el refresh token y
// reintentar; solo si el refresh falla vamos al login. Así una sesión larga no
// se rompe cuando caduca el access token (30 min).
let refreshing: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  const rt = tokenStore.refresh;
  if (!rt) return null;
  try {
    // axios "pelado" (sin interceptores) para evitar recursión.
    const { data } = await axios.post("/api/v1/auth/refresh", { refresh_token: rt });
    tokenStore.set(data.access_token, data.refresh_token);
    return data.access_token;
  } catch {
    return null;
  }
}

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    const is401 = error.response?.status === 401;
    const isAuthCall = original?.url?.includes("/auth/");
    if (is401 && original && !original._retry && !isAuthCall && tokenStore.refresh) {
      original._retry = true;
      if (!refreshing) {
        refreshing = refreshAccessToken().finally(() => {
          refreshing = null;
        });
      }
      const newToken = await refreshing;
      if (newToken) {
        original.headers = original.headers ?? {};
        original.headers.Authorization = `Bearer ${newToken}`;
        return api(original);
      }
    }
    if (is401 && tokenStore.access) {
      tokenStore.clear();
      if (!location.pathname.startsWith("/login")) {
        location.href = "/login";
      }
    }
    return Promise.reject(error);
  },
);

/** Garantiza un access token válido (renovándolo si hace falta). Para la consola. */
export async function ensureFreshToken(): Promise<string | null> {
  try {
    await api.get("/me");
    return tokenStore.access;
  } catch {
    return tokenStore.access;
  }
}
