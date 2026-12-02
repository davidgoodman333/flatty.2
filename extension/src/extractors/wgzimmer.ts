// WG-Zimmer listing pages (www.wgzimmer.ch/wg-zimmer/<region>/<place>-<code>.html): plain HTML.
//
// Only the description sections are sent, not the facts list next to them: it says "Möbliert: Nein"
// and "Bis: Unbefristet", which the back-end's text reading (app/text.py) would take for "furnished"
// and "temporary", because it looks for the words "möbliert" and "befristet".
import { blockText, cut, emptyFields, lineOf, parseChf, type Extraction, type Page } from "./common";

const ADDRESS_LABEL = /^(adresse|address|indirizzo)$/i;

export function extractWgzimmer({ url, doc }: Page): Extraction {
  const notes: string[] = [];
  const fields = emptyFields();
  // The listing's id starts with the code at the end of the address (…-0a1b2c3d.html).
  const code = url.pathname.match(/-([0-9a-f]{8})\.html$/)?.[1] ?? "";
  const page = Array.from(doc.querySelectorAll<HTMLElement>(".ad-page[data-ad-id]")).find((element) => element.dataset.adId?.startsWith(code));
  if (!page) {
    notes.push("Flatty couldn’t find the listing on this page. Fill in the fields yourself, or reload the page and try again.");
    return { fields, notes };
  }
  fields.title = lineOf(doc.querySelector(".page__title-text")) ?? lineOf(doc.querySelector("main h1"));
  fields.rent = parseChf(lineOf(page.querySelector(".ad-page__rent-value")));
  page.querySelectorAll(".ad-page__facts .ad-page__fact").forEach((fact) => {
    if (ADDRESS_LABEL.test(lineOf(fact.querySelector("dt")) ?? "")) fields.address = blockText(fact.querySelector("dd"))?.replace(/\n/g, ", ") ?? null;
  });
  const sections = Array.from(page.querySelectorAll(".ad-page__text"))
    .map((section) => [lineOf(section.querySelector("h2")), blockText(section.querySelector(".ad-page__text-body"))].filter(Boolean).join("\n"))
    .filter(Boolean);
  fields.description = cut(sections.join("\n\n") || null, notes);
  // Rooms and m² aren't separate facts on WG-Zimmer (a room in a shared flat); they may be in the text.
  return { fields, notes };
}
