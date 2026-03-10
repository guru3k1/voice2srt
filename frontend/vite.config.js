import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      "/process": "http://localhost:8000",
      "/status": "http://localhost:8000",
      "/segments": "http://localhost:8000",
      "/export": "http://localhost:8000",
      "/audio": "http://localhost:8000",
    },
  },
});
