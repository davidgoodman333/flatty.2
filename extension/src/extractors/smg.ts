// Homegate and ImmoScout24: the same platform (SMG), the same page structure.
//
// Both sites show listings machine-translated into the interface language (English, French or
// Italian); the landlord's own text is only in the page's data. That matters to Flatty: the language
// of the listing changes the reply likelihood, and the e-mail should be in the landlord's language.
// So the extractor reads, in this order:
//   1. the page's data (window.__PINIA_INITIAL_STATE__, read as text from its <script> element), if it
//      belongs to the listing in the address: the original title and description, rent, rooms, m²,
//      address. That is the case after a normal page load.
//   2. otherwise (the student came from search results without a page load, and the data still belongs
//      to the previous page) what the page shows, from its elements and its JSON-LD.
import type { ListingFields } from "../messages";
import { blockText, byComponent, cut, emptyFields, htmlToText, jsonLd, lineOf, parseChf, parseNumber, type Extraction, type Page } from "./common";

type Json = Record<string, unknown>;
const obj = (value: unknown): Json => (value && typeof value === "object" ? (value as Json) : {});
const str = (value: unknown): string | null => (typeof value === "string" && value.trim() ? value.trim() : null);

const LANGUAGE_NAMES: Record<string, string> = { de: "German", fr: "French", it: "Italian", en: "English" };

function pageData(doc: Document): Json | null {
  for (const script of Array.from(doc.querySelectorAll("script:not([src])"))) {
    const text = script.textContent ?? "";
    const start = text.indexOf("window.__PINIA_INITIAL_STATE__");
    if (start === -1) continue;
    const json = text.slice(text.indexOf("=", start) + 1).trim().replace(/;\s*$/, "");
    try {
      return obj(JSON.parse(json));
    } catch {
      return null;
    }
  }
  return null;
}

function fromPageData({ doc }: Page, listingId: string, siteName: string): Extraction | null {
  const listing = obj(obj(obj(pageData(doc)).listing).listing);
  if (String(listing.id ?? "") !== listingId) return null; // the data belongs to another page
  const localization = obj(listing.localization);
  const primary = str(localization.primary) ?? "de";
  const text = obj(obj(localization[primary]).text);
  const address = obj(listing.address);
  const street = str(address.street);
  const place = [str(address.postalCode), str(address.locality)].filter(Boolean).join(" ");
  const notes: string[] = [];
  const shown = (doc.documentElement.lang || "").slice(0, 2);
  if (shown && shown !== primary && obj(localization[shown]).isMachineTranslated) {
    notes.push(
      `${siteName} shows this listing machine-translated into ${LANGUAGE_NAMES[shown] ?? shown}. ` +
        `Flatty reads the landlord’s original ${LANGUAGE_NAMES[primary] ?? primary} text instead.`,
    );
  }
  const fields: ListingFields = {
    title: str(text.title),
    rent: parseNumber(obj(obj(listing.prices).rent).gross as number | undefined),
    rooms: parseNumber(obj(listing.characteristics).numberOfRooms as number | undefined),
    surface: parseNumber(obj(listing.characteristics).livingSpace as number | undefined),
    address: [street, place].filter(Boolean).join(", ") || null,
    description: cut(htmlToText(str(text.description)), notes),
  };
  return fields.title || fields.description ? { fields, notes } : null;
}

function fromElements({ url, doc }: Page, siteName: string): Extraction {
  const notes: string[] = [];
  const fields = emptyFields();
  const title = lineOf(byComponent("ListingTitle", doc));
  // The page wraps the title in straight quotes: "Cozy 2-room apartment …"
  fields.title = title ? title.replace(/^"([\s\S]*)"$/, "$1").trim() : null;
  fields.rent = parseChf(lineOf(byComponent("SpotlightAttributesPrice", doc)?.querySelector('[class*="SpotlightAttributesPrice_value"]')));
  if (fields.rent === null) {
    // The JSON-LD offer, if it is about this page.
    const here = `${url.origin}${url.pathname}`.replace(/\/$/, "");
    for (const item of jsonLd(doc)) {
      const url = String(item.url ?? "").replace(/\/$/, "");
      const offers = Array.isArray(item.offers) ? item.offers : [item.offers];
      if (url === here) fields.rent ??= parseChf(String(obj(offers[0]).price ?? ""));
    }
  }
  fields.rooms = parseNumber(lineOf(byComponent("SpotlightAttributesNumberOfRooms", doc)?.querySelector('[class*="SpotlightAttributesNumberOfRooms_value"]')));
  fields.surface = parseNumber(lineOf(byComponent("SpotlightAttributesUsableSpace", doc)?.querySelector('[class*="SpotlightAttributesUsableSpace_value"]')));
  fields.address = lineOf(byComponent("AddressDetails_address", doc))?.replace(/,\s*,/g, ",") ?? null;
  fields.description = cut(blockText(byComponent("Description_descriptionBody", doc)), notes);
  const shown = (doc.documentElement.lang || "").slice(0, 2);
  if (shown && shown !== "de") {
    notes.push(
      `${siteName} may show this listing machine-translated into ${LANGUAGE_NAMES[shown] ?? shown}, and Flatty can only read what the page shows. ` +
        "To read the landlord’s original text, reload this page and click “Check with Flatty” again.",
    );
  }
  if (!fields.title && !fields.description) notes.push(`Flatty couldn’t find the listing on this page. Fill in the fields yourself, or reload the page and try again.`);
  return { fields, notes };
}

export function extractSmg(page: Page, siteName: string): Extraction {
  const listingId = page.url.pathname.match(/\/(\d{6,})\/?$/)?.[1] ?? "";
  return fromPageData(page, listingId, siteName) ?? fromElements(page, siteName);
}
