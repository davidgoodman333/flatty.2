// Runs in a stripped copy of a saved listing page (see test-extractors.mjs): reads it with the same
// extractor the extension uses and shows what would be sent, plus the listing-page address rules.
import { EXTRACTORS } from "../src/extractors";
import { listingText } from "../src/listingText";
import { siteForHost } from "../src/sites";

const root = document.documentElement;
const url = new URL(root.dataset.flattyUrl ?? "");
const site = siteForHost(url.hostname);
const extract = site ? EXTRACTORS[site.key] : undefined;
const result = extract ? extract({ url, doc: document }) : null;

const addresses = (root.dataset.flattyAddresses ?? "").split(" ").filter(Boolean);
const rules = addresses.map((address) => {
  const parsed = new URL(address);
  const owner = siteForHost(parsed.hostname);
  return { address, site: owner?.key ?? null, listingPage: owner ? owner.isListingPath(parsed.pathname) : false };
});

// The same page as after arriving from search results without a page load: its data then belongs to
// another page. Simulated by reading a copy without the data script.
const stale = document.cloneNode(true) as Document;
stale.querySelectorAll('script[type="text/plain"]').forEach((script) => script.remove());
const fallback = extract ? extract({ url, doc: stale }) : null;

const report = {
  site: site?.key ?? null, url: url.href, notes: result?.notes ?? [], fields: result?.fields ?? null, text: result ? listingText(result.fields) : null,
  withoutPageData: fallback && { notes: fallback.notes, fields: { ...fallback.fields, description: fallback.fields.description?.slice(0, 160) ?? null } },
  rules,
};
const output = document.createElement("pre");
output.id = "flatty-result";
output.textContent = JSON.stringify(report, null, 2);
document.body.prepend(output);
