// Build configuration for the Flatty Chrome extension. Run it through build.mjs (pnpm build:extension),
// which builds twice into extension/dist:
//   mode "content": the content script, as one classic script (IIFE), because Chrome doesn't load
//                   content scripts declared in manifest.json as ES modules;
//   any other mode: the side panel and the service worker, as ES modules.
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const here = fileURLToPath(new URL(".", import.meta.url));
const outDir = resolve(here, "dist");

export default defineConfig(({ mode }) =>
  mode === "content"
    ? {
        root: here,
        publicDir: false,
        build: {
          outDir,
          emptyOutDir: false, // build.mjs empties dist once, before both builds
          lib: { entry: resolve(here, "src/content.ts"), formats: ["iife"], name: "FlattyContent", fileName: () => "content.js" },
        },
      }
    : {
        root: here,
        base: "./",
        plugins: [react(), tailwindcss()],
        build: {
          outDir,
          emptyOutDir: false,
          modulePreload: { polyfill: false }, // no inline scripts: the extension's CSP doesn't allow them
          rolldownOptions: {
            input: { sidepanel: resolve(here, "sidepanel.html"), background: resolve(here, "src/background.ts") },
            output: {
              // manifest.json points at background.js, so its name must not carry a hash.
              entryFileNames: (chunk) => (chunk.name === "background" ? "background.js" : "assets/[name]-[hash].js"),
            },
          },
        },
      },
);
