import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend runs on :8010 during development. Proxying /api keeps the
// browser same-origin (no CORS juggling) and mirrors a production setup
// where the API is served behind the same host.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8010",
        changeOrigin: true,
      },
      "/w": {
        target: "http://127.0.0.1:8010",
        changeOrigin: true,
      },
    },
  },
});
