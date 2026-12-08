import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { tanstackRouter } from "@tanstack/router-plugin/vite";

const target = process.env.API ?? "http://localhost:8000";
const proxy = { "/ws": { target, ws: true }, "/api": target, "/admin": target, "/static": target };

// `npm run build` puts the files Django serves as static in backend/frontend_build (STATICFILES_DIRS) and
// writes index.html as a Django template in backend/templates/, so one origin serves the site, /api, /admin and /ws.
const BACKEND = path.resolve(import.meta.dirname, "../backend");
const STATIC_URL = "/static/"; // must equal Django's STATIC_URL

/** Turns the built index.html into a Django template: `{% load static %}` and every asset URL through `{% static %}`. */
const djangoIndex = () => ({
  name: "django-index",
  apply: "build",
  writeBundle(options) {
    const built = path.join(options.dir, "index.html");
    const html = fs
      .readFileSync(built, "utf8")
      .replace(/(\s(?:src|href))="([^"]+)"/g, (whole, attr, url) =>
        url.startsWith(STATIC_URL) ? `${attr}="{% static '${url.slice(STATIC_URL.length)}' %}"` : whole,
      );
    fs.mkdirSync(path.join(BACKEND, "templates"), { recursive: true });
    fs.writeFileSync(path.join(BACKEND, "templates", "index.html"), `{% load static %}\n${html}`);
    fs.rmSync(built); // a template, not a public static file
  },
});

export default defineConfig(({ command }) => ({
  base: command === "build" ? STATIC_URL : "/", // dev keeps serving from /, the proxy below is for `npm run dev` only
  build: {
    outDir: path.join(BACKEND, "frontend_build"),
    emptyOutDir: true,
    assetsInlineLimit: 16384, // the dice images become data URIs: no requests, nothing to wait for
  },
  plugins: [tanstackRouter({ target: "react", autoCodeSplitting: true }), react(), djangoIndex()],
  server: { proxy, port: 8002, allowedHosts: ["milk.softspin.co.ke"] },
  preview: { proxy },
}));
