// The listing sites the extension works on, and which of their addresses are single listing pages.
// Nothing else (search results, maps, account pages) ever shows the button.

export type SiteKey = "flatfox" | "homegate" | "immoscout24" | "wgzimmer";

// Homegate and ImmoScout24 run on the same platform (SMG): a rental listing is /<rent word>/<number>.
const SMG_LISTING = /^\/(?:[a-z]{2}\/)?(?:rent|mieten|louer|affittare)\/\d{6,}\/?$/;

export type Site = {
  key: SiteKey;
  name: string;
  /** How the listing goes to Flatty: Flatfox as a link (the back-end reads Flatfox's public API, which
   * backend/LEGAL.md allows); the others as text read in the student's browser, because their terms
   * forbid automated reading (Flatty never opens their links). */
  sends: "url" | "text";
  hosts: string[];
  isListingPath: (path: string) => boolean;
};

export const SITES: Site[] = [
  {
    key: "flatfox",
    name: "Flatfox",
    sends: "url",
    hosts: ["flatfox.ch"],
    // A listing's address ends in its number, e.g. /en/flat/…/1234567/ (the back-end reads the same number).
    // Search results are /en/search/?…
    isListingPath: (path) => /\/\d{4,}\/?$/.test(path),
  },
  {
    key: "homegate",
    name: "Homegate",
    sends: "text",
    hosts: ["homegate.ch"],
    // /rent/4001234567 (English), /mieten/…, /louer/…, /affittare/…; search results are /rent/real-estate/…
    isListingPath: (path) => SMG_LISTING.test(path),
  },
  {
    key: "immoscout24",
    name: "ImmoScout24",
    sends: "text",
    hosts: ["immoscout24.ch"],
    // Same platform and addresses as Homegate: /rent/4007654321; search results are /en/real-estate/rent/…
    isListingPath: (path) => SMG_LISTING.test(path),
  },
  {
    key: "wgzimmer",
    name: "WG-Zimmer",
    sends: "text",
    hosts: ["wgzimmer.ch"],
    // /wg-zimmer/bern/3006-bern-0a1b2c3d.html; search results are /wgzimmer/search/mate.html?…
    isListingPath: (path) => /^\/(?:[a-z]{2}\/)?(?!wgzimmer\/)[a-z-]+\/[a-z0-9-]+\/[a-z0-9-]+-[0-9a-f]{8}\.html$/.test(path),
  },
];

export const SITE_NAMES = ["Flatfox", "Homegate", "ImmoScout24", "WG-Zimmer"];

export function siteForHost(hostname: string): Site | null {
  const host = hostname.toLowerCase().replace(/^www\./, "");
  return SITES.find((site) => site.hosts.includes(host)) ?? null;
}

export function isFlatfoxUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" && siteForHost(parsed.hostname)?.key === "flatfox";
  } catch {
    return false;
  }
}
