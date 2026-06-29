import { AxiosError } from "axios";

/** Extrae un mensaje legible del error de la API (FastAPI `detail`). */
export function apiError(e: unknown): string {
  if (e instanceof AxiosError) {
    const detail = e.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
    return e.message;
  }
  return "Error inesperado";
}
