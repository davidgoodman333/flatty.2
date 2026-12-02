// The text sent to Flatty for a listing from a text site, built from the fields the student saw and
// could edit in the preview. Title first: the back-end (app/text.py, listing_from_text) takes the
// first line as the title, finds the rent after "CHF", the rooms before "rooms" and the m² before "m²".
import type { ListingFields } from "./messages";

const number = (value: number) => (Number.isInteger(value) ? String(value) : String(value).replace(/\.0+$/, ""));

export function listingText(fields: ListingFields): string {
  return [
    fields.title?.trim(),
    fields.rent ? `CHF ${Math.round(fields.rent)}` : null,
    fields.rooms ? `${number(fields.rooms)} rooms` : null,
    // Whole m²: the back-end only reads 2–3 digits before "m²", so "16.5 m²" would be skipped.
    fields.surface ? `${Math.round(fields.surface)} m²` : null,
    fields.address?.trim(),
    fields.description?.trim() ? `\n${fields.description.trim()}` : null,
  ]
    .filter(Boolean)
    .join("\n");
}
