import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";

// En dev, el proxy reenvía /api al backend (servicio docker "backend").
// Así el navegador llama siempre al mismo origen y evitamos CORS.
const API_TARGET = process.env.VITE_API_TARGET || "http://backend:8000";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  // noVNC usa top-level await -> el optimizador necesita un target moderno.
  optimizeDeps: { esbuildOptions: { target: "esnext" } },
  build: { target: "esnext" },
  server: {
    host: true,
    port: 5173,
    proxy: {
      // ws: true → reenvía también el WebSocket de la consola noVNC.
      "/api": { target: API_TARGET, changeOrigin: true, ws: true },
      "/health": { target: API_TARGET, changeOrigin: true },
    },
  },
});
