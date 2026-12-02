// Checks the extractors against saved listing pages, without the sites' own scripts.
//
//   node extension/scripts/test-extractors.mjs
//
// Input: extension/fixtures/<site>.html (homegate, immoscout24, wgzimmer): a listing page saved from
// the browser (Safari "Web Archive" works: unpack it with `plutil` or Python's plistlib, or save the
// page source). Fixtures are git-ignored: they hold landlords' names and copyrighted text.
// Output: extension/fixtures/test/<site>.html, a copy with every script removed except the page's
// data, a Content-Security-Policy that blocks all network access except the local Flatty back-end
// (so the extracted text can be checked there), and the test bundle, which shows what the extractor
// read and what would be sent. Serve the folder locally and open each page.
import { mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const fixtures = fileURLToPath(new URL("../fixtures/", import.meta.url));
const out = `${fixtures}test/`;
// Every saved page in the folder (e.g. homegate.html, wgzimmer.html, wgzimmer-en.html).
const SITES = (await readdir(fixtures)).filter((name) => name.endsWith(".html")).map((name) => name.slice(0, -5));
// Addresses to test the listing-page rules on: listings and search results from each site.
const ADDRESSES = [
  "https://www.homegate.ch/rent/4001234567",
  "https://www.homegate.ch/rent/real-estate/city-bern/matching-list",
  "https://www.immoscout24.ch/rent/4007654321",
  "https://www.immoscout24.ch/en/real-estate/rent/city-bern",
  "https://www.wgzimmer.ch/wg-zimmer/bern/3006-bern-0a1b2c3d.html",
  "https://www.wgzimmer.ch/wgzimmer/search/mate.html?q=&km=&region=bern",
  "https://flatfox.ch/fr/flat/8049-zurich/12345678/",
  "https://flatfox.ch/en/search/?east=7.495558&north=47.029697&query=Bern",
];

await mkdir(out, { recursive: true });
await build({
  configFile: false,
  logLevel: "warn",
  build: {
    outDir: out,
    emptyOutDir: false,
    lib: { entry: fileURLToPath(new URL("./extract-test.ts", import.meta.url)), formats: ["iife"], name: "FlattyExtractTest", fileName: () => "extract-test.js" },
  },
});

for (const site of SITES) {
  let html;
  try {
    html = await readFile(`${fixtures}${site}.html`, "utf8");
  } catch {
    console.log(`${site}: no fixture, skipped`);
    continue;
  }
  // The address it was saved from (Chrome writes it in a comment), else the page's own og:url.
  const pageUrl = html.match(/saved from url=\(\d+\)(\S+)/)?.[1] ?? html.match(/<meta[^>]+property="og:url"[^>]+content="([^"]+)"/)?.[1] ?? "";
  const clean = html
    // Keep JSON-LD and the page's data (as inert text); drop every other script.
    .replace(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi, (whole, attributes, body) => {
      if (/application\/ld\+json/.test(attributes)) return whole;
      if (body.includes("__PINIA_INITIAL_STATE__")) return `<script type="text/plain">${body}</script>`;
      return "";
    })
    .replace(/<(iframe|noscript|object|embed)\b[\s\S]*?<\/\1>/gi, "")
    .replace(/<link\b[^>]*>/gi, "")
    .replace(/\s(src|srcset|poster)="[^"]*"/gi, "")
    .replace(/<html\b([^>]*)>/i, `<html$1 data-flatty-url="${pageUrl}" data-flatty-addresses="${ADDRESSES.join(" ")}">`)
    .replace(/<head\b([^>]*)>/i, `<head$1><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src http://localhost:8000">`)
    .replace(/<\/body>/i, '<script src="./extract-test.js"></script></body>');
  await writeFile(`${out}${site}.html`, clean);
  console.log(`${site}: ${pageUrl} -> fixtures/test/${site}.html`);
}
