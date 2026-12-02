// Helpers shared by the extractors. They run in the content script, only after the student clicked
// "Check with Flatty", and only read the page the student has open.
import type { ListingFields } from "../messages";

/** What an extractor read, and what the student should know about it (shown in the preview). */
export type Extraction = { fields: ListingFields; notes: string[] };

/** The page to read: its address and document (the open tab's, or a saved page in tests). */
export type Page = { url: URL; doc: Document };

/** Long descriptions are cut here; the back-end reads at most this much of a fetched page too. */
export const MAX_DESCRIPTION = 6000;

export const emptyFields = (): ListingFields => ({ title: null, rent: null, rooms: null, surface: null, address: null, description: null });

/** The visible text of an element, on one line. */
export function lineOf(element: Element | null | undefined): string | null {
  const text = (element?.textContent ?? "").replace(/\s+/g, " ").trim();
  return text || null;
}

/** "CHF 1,250.–", "1’250", "CHF 650" → 1250 / 650. */
export function parseChf(text: string | null | undefined): number | null {
  if (!text) return null;
  const match = text.replace(/\.[–-]+|\.00\b/g, "").match(/\d[\d'’,\s]*/);
  if (!match) return null;
  const value = Number(match[0].replace(/[^\d]/g, ""));
  return Number.isFinite(value) && value > 0 ? value : null;
}

/** "2", "1.5", "1½", "3,5", "54 m2" → a number. */
export function parseNumber(text: string | number | null | undefined): number | null {
  if (typeof text === "number") return Number.isFinite(text) ? text : null;
  if (!text) return null;
  const match = text.replace("½", ".5").match(/\d+(?:[.,]\d+)?/);
  if (!match) return null;
  const value = Number(match[0].replace(",", "."));
  return Number.isFinite(value) ? value : null;
}

/** Text of an element with its paragraphs and list items on separate lines. */
export function blockText(root: Element | null | undefined): string | null {
  if (!root) return null;
  const lines: string[] = [];
  let line = "";
  let bullet = false; // the next line starts a list item
  const flush = () => {
    const trimmed = line.replace(/\s+/g, " ").trim();
    if (trimmed) {
      lines.push(bullet ? `- ${trimmed}` : trimmed);
      bullet = false;
    }
    line = "";
  };
  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      line += node.textContent ?? "";
      return;
    }
    if (!(node instanceof Element) || ["SCRIPT", "STYLE", "NOSCRIPT", "SVG", "BUTTON"].includes(node.tagName)) return;
    const block = /^(P|DIV|LI|UL|OL|H[1-6]|SECTION|BR|TR|DT|DD)$/.test(node.tagName);
    if (block) flush();
    if (node.tagName === "LI") bullet = true;
    node.childNodes.forEach(walk);
    if (block) flush();
  };
  walk(root);
  flush();
  return lines.join("\n") || null;
}

/** Text of an HTML fragment (from a page's own data), parsed without running anything. */
export function htmlToText(html: string | null | undefined): string | null {
  if (!html) return null;
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, "text/html");
  return blockText(doc.body.firstElementChild);
}

export function cut(text: string | null, notes: string[]): string | null {
  if (!text || text.length <= MAX_DESCRIPTION) return text;
  notes.push(`The description is long, so Flatty sends its first ${MAX_DESCRIPTION.toLocaleString("en")} characters.`);
  return `${text.slice(0, MAX_DESCRIPTION).trimEnd()}…`;
}

/** The page's JSON-LD blocks (structured data that sites add for search engines). */
export function jsonLd(doc: Document): Record<string, unknown>[] {
  const items: Record<string, unknown>[] = [];
  doc.querySelectorAll('script[type="application/ld+json"]').forEach((script) => {
    try {
      const data: unknown = JSON.parse(script.textContent ?? "");
      for (const item of Array.isArray(data) ? data : [data]) if (item && typeof item === "object") items.push(item as Record<string, unknown>);
    } catch {
      // not valid JSON: ignore
    }
  });
  return items;
}

/** The first element whose class name starts with this component name (class names end in a build hash). */
export const byComponent = (name: string, root: ParentNode) => root.querySelector(`[class^="${name}_"], [class*=" ${name}_"]`);
