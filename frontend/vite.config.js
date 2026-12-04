import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { tanstackRouter } from "@tanstack/router-plugin/vite";

const target = process.env.API ?? "http://localhost:8000";
const proxy = { "/ws": { target, ws: true }, "/api": target, "/admin": target, "/static": target };

export default defineConfig({
  build: { assetsInlineLimit: 16384 }, // the dice images become data URIs: no requests, nothing to wait for
  plugins: [tanstackRouter({ target: "react", autoCodeSplitting: true }), react()],
  server: { proxy, port: 8002, allowedHosts: ["milk.softspin.co.ke"] },
  preview: { proxy },
});
