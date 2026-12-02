// Builds the Chrome extension into extension/dist.
//   node extension/build.mjs           one build (pnpm build:extension)
//   node extension/build.mjs --watch   rebuild on every change (pnpm dev:extension)
// Two builds are needed because the content script must be a classic script (see vite.config.ts).
import { rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const configFile = fileURLToPath(new URL("./vite.config.ts", import.meta.url));
const outDir = fileURLToPath(new URL("./dist", import.meta.url));
const watch = process.argv.includes("--watch");

await rm(outDir, { recursive: true, force: true });
for (const mode of ["production", "content"]) {
  await build({ configFile, mode, build: watch ? { watch: {} } : {} });
}
if (watch) console.log("\nWatching extension/ for changes. After a rebuild, click the reload icon on chrome://extensions.");
