import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/go2rtc": {
        target: "http://localhost:1984",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/go2rtc/, ""),
      },
    },
  },
});
