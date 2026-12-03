// The fixed sentences of the application e-mail, in both e-mail languages. The local AI writes only the
// greeting, the paragraph about the student and the closing (/api/generate with parts "core"); these
// sentences are added here, so dates and contact details are always exact, the contact details never go
// to the AI, and ticking a tip changes both language versions at once without rewriting the draft.
// What goes in follows the landlord interview (E01): who you are (hobbies, having lived in a shared flat),
// move-in date and a long stay, non-smoker and no pets, contact details, coming to the viewing, and a
// guarantor only with an explanation. The tone is relaxed and friendly on purpose. A permit or bank account
// isn't listed: the e-mail ends with an open offer to send whatever documents the landlord needs instead
// (E01 didn't mind what a student can't provide yet, and asks for documents herself when interested).
// The dates are always in the draft (E01 counted the move-in date strongly; the setup asks for it, and the
// draft asks again if the search has none); the other tips are added only when the student ticks them.
import type { EmailLanguage } from "./api";

export type TipKey = "nonSmoker" | "noPets" | "working" | "guarantor" | "inPerson" | "flatshare";
export type Contact = { phone: string; email: string };

export type EmailFacts = {
  tips: string[];
  hobbies: string[]; // HOBBIES keys
  contact: Contact | null;
  neededFrom: string;
  neededUntil: string;
  viewingPerson: boolean; // someone can attend viewings on the student's behalf (profile)
  hasGuarantor: boolean; // profile; the guarantor tip is offered only then
  temporary: boolean; // the listing is short-term, temporary or a sublet: no "long stay" in the e-mail
  shared: boolean; // a room in a shared flat: only then does having lived in a shared flat go in
  smiley: string; // "" or the smiley that ends the last line, mirroring the listing (listingSmiley)
};

// The listing's own tone: if it uses ":)" (or ";)") or an emoji, the e-mail's last line ends with one too.
// A friendly face is mirrored as it is; decorative emoji (📍, 🏡, 💰) become 😊. Mostly private room
// listings do this (32%); agencies never do. Fixed text, in both languages; the student can delete it.
const FACES = /[\u{1F600}-\u{1F60F}\u{1F642}\u{1F643}\u{1F917}\u{1F970}\u{263A}]/u;
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B50}]/u;
const EMOTICON = /(^|[^\w:/])[:;]-?\)(?!\w)/;
export function listingSmiley(text: string): string {
  if (EMOTICON.test(text)) return ":)";
  const face = text.match(FACES);
  if (face) return face[0];
  return EMOJI.test(text) ? "😊" : "";
}

// Hobby chips: the label, then the word in the English and the German sentence.
export const HOBBIES: [string, string, string, string][] = [
  ["cooking", "Cooking", "cooking", "Kochen"],
  ["reading", "Reading", "reading", "Lesen"],
  ["travelling", "Travelling", "travelling", "Reisen"],
  ["hiking", "Hiking", "hiking", "Wandern"],
  ["sports", "Sports", "sports", "Sport"],
  ["music", "Music", "music", "Musik"],
];

// One slot is one fact. Three places in the e-mail:
//   about     – at the end of the paragraph about the student (after the AI's text)
//   practical – one paragraph before the closing, written as flowing text (composePractical)
//   thanks    – the last line before the closing
type Slot = "flatshare" | "hobbies" | "stay" | "home" | "working" | "guarantor" | "contact" | "viewing" | "thanks";
type Group = "about" | "practical" | "thanks";
const GROUPS: Record<Group, Slot[]> = {
  about: ["flatshare", "hobbies"],
  practical: ["stay", "home", "working", "guarantor", "viewing", "contact"],
  thanks: ["thanks"],
};
const GROUP_NAMES: Group[] = ["about", "practical", "thanks"];
const groupOf = (slot: Slot) => (GROUPS.about.includes(slot) ? "about" : GROUPS.practical.includes(slot) ? "practical" : "thanks");

const has = (facts: EmailFacts, tip: TipKey) => facts.tips.includes(tip);

const formatDate = (iso: string, language: EmailLanguage) => {
  const date = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(language === "German" ? "de-CH" : "en-GB", { day: "numeric", month: "long", year: "numeric" });
};

const list = (items: string[], german: boolean) =>
  items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")}${german ? " und " : " and "}${items[items.length - 1]}`;

// The last line before the closing: a friendly, open offer of documents, naming none (the landlord decides
// what she needs, and user test T11 didn't want promises of particular documents), and looking forward to
// a reply. It replaces the formal "Thank you for your consideration".
const CLOSING_LINE_TEXT = {
  English: "I'm glad to send you any documents you might need, and I'd be happy to hear from you soon.",
  German: "Gerne schicke ich Ihnen alle Unterlagen, die Sie benötigen, und ich freue mich, bald von Ihnen zu hören.",
};

function sentence(slot: Slot, facts: EmailFacts, language: EmailLanguage): string | null {
  const german = language === "German";
  switch (slot) {
    case "flatshare":
      // Only for a room in a shared flat; the tick is remembered, so it must not carry over to a studio or flat.
      if (!has(facts, "flatshare") || !facts.shared) return null;
      return german
        ? "Ich habe auch schon in einer WG gewohnt, also weiss ich wie das Zusammenleben funktioniert und packe gerne mit an."
        : "I've also lived in a shared flat before, so I know how living together works and I'm happy to do my part.";
    case "hobbies": {
      const words = HOBBIES.filter(([key]) => facts.hobbies.includes(key)).map(([, , english, germanWord]) => (german ? germanWord : english));
      if (!words.length) return null;
      return german ? `In meiner Freizeit mag ich ${list(words, true)}.` : `In my free time I really like ${list(words, false)}.`;
    }
    case "stay": {
      // Always in. The dates come from the setup; "Until" left empty means an open-ended stay, which is
      // said only for a listing that isn't temporary.
      const from = facts.neededFrom ? formatDate(facts.neededFrom, language) : "";
      const until = facts.neededUntil ? formatDate(facts.neededUntil, language) : "";
      if (from && until) return german ? `Ich suche etwas vom ${from} bis zum ${until}.` : `I'm looking for a place from ${from} until ${until}.`;
      if (until) return german ? `Ich suche etwas bis zum ${until}.` : `I'm looking for a place until ${until}.`;
      if (from && facts.temporary) return german ? `Ich könnte ab dem ${from} einziehen.` : `I could move in from ${from}.`;
      if (from) return german ? `Ich könnte ab dem ${from} einziehen und würde gerne länger bleiben.` : `I could move in from ${from} and I'd like to stay long-term.`;
      return null;
    }
    case "home": {
      const smoke = has(facts, "nonSmoker"), pets = has(facts, "noPets");
      if (smoke && pets) return german ? "Ich rauche nicht und habe keine Haustiere." : "I don't smoke and I don't have any pets.";
      if (smoke) return german ? "Ich rauche nicht." : "I don't smoke.";
      if (pets) return german ? "Haustiere habe ich keine." : "I don't have any pets.";
      return null;
    }
    case "working":
      if (!has(facts, "working")) return null;
      return german ? "Neben dem Studium arbeite ich auch noch." : "Besides my studies, I also have a job.";
    case "guarantor":
      if (!has(facts, "guarantor") || !facts.hasGuarantor) return null;
      return german
        ? "Falls es hilft, kann eine Person mit Wohnsitz in der Schweiz für mich bürgen."
        : "If it helps, I have a guarantor living in Switzerland who can co-sign the lease.";
    case "contact": {
      const phone = facts.contact?.phone.trim() ?? "", email = facts.contact?.email.trim() ?? "";
      if (phone && email) return german ? `Sie erreichen mich jederzeit unter ${phone} oder per E-Mail an ${email}.` : `You can reach me anytime at ${phone} or by e-mail at ${email}.`;
      if (phone) return german ? `Sie erreichen mich jederzeit unter ${phone}.` : `You can reach me anytime at ${phone}.`;
      if (email) return german ? `Sie erreichen mich jederzeit per E-Mail an ${email}.` : `You can reach me anytime by e-mail at ${email}.`;
      return null;
    }
    case "viewing":
      // A viewing is offered only if someone can actually come.
      if (has(facts, "inPerson")) {
        return german
          ? "Ich würde sehr gerne persönlich zu einer Besichtigung vorbeikommen, wann immer es Ihnen passt."
          : "I'd love to come by for a viewing in person whenever it suits you.";
      }
      if (facts.viewingPerson) {
        return german
          ? "Falls ich selbst nicht kommen kann, kann eine Vertrauensperson die Besichtigung für mich machen."
          : "If I can't make it myself, someone I trust can come to the viewing for me.";
      }
      return null;
    case "thanks":
      return facts.smiley ? `${CLOSING_LINE_TEXT[language].replace(/\.$/, "")} ${facts.smiley}` : CLOSING_LINE_TEXT[language];
  }
}

// --- The practical paragraph as flowing text ------------------------------------------------------
// One sentence per fact reads like a list ("I don't smoke. If I can't make it myself, …"). So short facts are
// joined in pairs with ", and" ("I also don't smoke, and if I can't make it myself, someone I trust can come
// to the viewing for me."), and the first one says "also"/"auch" when a sentence comes before it. The dates
// and the guarantor stay sentences of their own (sentence()). All wording is fixed, in both languages.
type Clause = { lead: string; follow: string; also?: string }; // lead: starts a sentence; follow: after ", and"; also: lead after another sentence
const STANDALONE: Slot[] = ["stay", "guarantor"];

function clause(slot: Slot, facts: EmailFacts, language: EmailLanguage): Clause | null {
  const german = language === "German";
  switch (slot) {
    case "home": {
      const smoke = has(facts, "nonSmoker"), pets = has(facts, "noPets");
      if (smoke && pets) return german
        ? { lead: "Ich rauche nicht und habe keine Haustiere", also: "Ich rauche auch nicht und habe keine Haustiere", follow: "ich rauche nicht und habe keine Haustiere" }
        : { lead: "I don't smoke or have any pets", also: "I also don't smoke or have any pets", follow: "I don't smoke or have any pets" };
      if (smoke) return german
        ? { lead: "Ich rauche nicht", also: "Ich rauche auch nicht", follow: "ich rauche nicht" }
        : { lead: "I don't smoke", also: "I also don't smoke", follow: "I don't smoke" };
      if (pets) return german
        ? { lead: "Haustiere habe ich keine", also: "Haustiere habe ich auch keine", follow: "ich habe keine Haustiere" }
        : { lead: "I don't have any pets", also: "I also don't have any pets", follow: "I don't have any pets" };
      return null;
    }
    case "working":
      if (!has(facts, "working")) return null;
      return german
        ? { lead: "Neben dem Studium arbeite ich auch noch", follow: "neben dem Studium arbeite ich noch" }
        : { lead: "Besides my studies, I also have a job", follow: "besides my studies I have a job" };
    case "viewing":
      if (has(facts, "inPerson")) return german
        ? { lead: "Ich würde sehr gerne persönlich zu einer Besichtigung vorbeikommen, wann immer es Ihnen passt", follow: "ich würde sehr gerne persönlich zu einer Besichtigung vorbeikommen, wann immer es Ihnen passt" }
        : { lead: "I'd love to come by for a viewing in person whenever it suits you", follow: "I'd love to come by for a viewing in person whenever it suits you" };
      if (facts.viewingPerson) return german
        ? { lead: "Falls ich selbst nicht kommen kann, kann eine Vertrauensperson die Besichtigung für mich machen", follow: "falls ich selbst nicht kommen kann, kann eine Vertrauensperson die Besichtigung für mich machen" }
        : { lead: "If I can't make it myself, someone I trust can come to the viewing for me", follow: "if I can't make it myself, someone I trust can come to the viewing for me" };
      return null;
    case "contact": {
      const text = sentence("contact", facts, language);
      if (!text) return null;
      const bare = text.replace(/\.$/, "");
      // German "Sie" stays capitalised after ", und".
      return { lead: bare, follow: german ? bare : bare.charAt(0).toLowerCase() + bare.slice(1) };
    }
    default:
      return null;
  }
}

function composePractical(facts: EmailFacts, language: EmailLanguage, only?: Slot[]): string | null {
  const joiner = language === "German" ? ", und " : ", and ";
  const parts: string[] = [];
  let run: Clause[] = [];
  const flush = () => {
    for (let index = 0; index < run.length; index += 2) {
      const first = run[index], second = run[index + 1];
      const lead = parts.length && first.also ? first.also : first.lead;
      parts.push(second ? `${lead}${joiner}${second.follow}.` : `${lead}.`);
    }
    run = [];
  };
  for (const slot of GROUPS.practical) {
    if (only && !only.includes(slot)) continue;
    if (STANDALONE.includes(slot)) {
      // Only a sentence that is there splits the pairs (an unticked guarantor doesn't).
      const item = sentence(slot, facts, language);
      if (item) {
        flush();
        parts.push(item);
      }
    } else {
      const item = clause(slot, facts, language);
      if (item) run.push(item);
    }
  }
  flush();
  return parts.length ? parts.join(" ") : null;
}

/** One place's text: the practical paragraph as flowing text, the others sentence after sentence. */
function composeGroup(group: Group, facts: EmailFacts, language: EmailLanguage, only?: Slot[]): string | null {
  if (group === "practical") return composePractical(facts, language, only);
  const items = GROUPS[group].filter((slot) => !only || only.includes(slot)).map((slot) => sentence(slot, facts, language)).filter((item): item is string => Boolean(item));
  return items.length ? items.join(" ") : null;
}

// The closing line ("Kind regards", "Freundliche Grüsse", …), as in backend/app/llm.py CLOSING_LINE.
const CLOSING_LINE = /^\s*(kind regards|best regards|warm regards|regards|sincerely|yours sincerely|yours faithfully|freundliche gr[üu]sse|mit freundlichen gr[üu]ssen|beste gr[üu]sse|liebe gr[üu]sse|herzliche gr[üu]sse)\b/i;

const tidy = (text: string) => text.replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n");

// Puts a new paragraph right before the closing line (or at the end if the student removed it).
function insertParagraph(text: string, paragraph: string): string {
  const lines = text.split("\n");
  for (let index = lines.length - 1; index >= Math.max(0, lines.length - 6); index -= 1) {
    if (CLOSING_LINE.test(lines[index])) {
      const before = lines.slice(0, index).join("\n").replace(/\s+$/, "");
      return tidy(`${before ? `${before}\n\n` : ""}${paragraph}\n\n${lines.slice(index).join("\n")}`);
    }
  }
  const head = text.replace(/\s+$/, "");
  return tidy(head ? `${head}\n\n${paragraph}` : paragraph);
}

// Puts a new paragraph right before the paragraph that contains position `at`.
function insertParagraphBefore(text: string, at: number, paragraph: string): string {
  const start = text.lastIndexOf("\n\n", at);
  const cut = start < 0 ? 0 : start + 2;
  return tidy(`${text.slice(0, cut)}${paragraph}\n\n${text.slice(cut)}`);
}

// Adds a sentence at the end of the paragraph about the student: the one right after the greeting.
function appendToIntro(text: string, item: string): string {
  const first = text.indexOf("\n\n");
  if (first < 0) return insertParagraph(text, item);
  const next = text.indexOf("\n\n", first + 2);
  const end = next < 0 ? text.length : next;
  const intro = text.slice(first + 2, end);
  if (!intro.trim() || CLOSING_LINE.test(intro)) return insertParagraph(text, item);
  const trimmedEnd = first + 2 + intro.replace(/\s+$/, "").length;
  return `${text.slice(0, trimmedEnd)} ${item}${text.slice(trimmedEnd)}`;
}

function removeSentence(text: string, item: string): string {
  const at = text.indexOf(item);
  if (at < 0) return text;
  let start = at, end = at + item.length;
  if (text[end] === " ") end += 1; // "… Removed. Next …" keeps one space
  else if (start > 0 && text[start - 1] === " ") start -= 1;
  return tidy(text.slice(0, start) + text.slice(end));
}

// Inserts one slot's sentence where it belongs, given the sentences already in the text.
function insertSlot(text: string, slot: Slot, item: string, locate: (other: Slot) => { at: number; end: number } | null): string {
  const group = GROUPS[groupOf(slot)];
  const position = group.indexOf(slot);
  const later = group.slice(position + 1).map(locate).filter((found) => found !== null);
  if (later.length) {
    const at = Math.min(...later.map((found) => found.at));
    return `${text.slice(0, at)}${item} ${text.slice(at)}`;
  }
  const earlier = group.slice(0, position).map(locate).filter((found) => found !== null);
  if (earlier.length) {
    const at = Math.max(...earlier.map((found) => found.end));
    return `${text.slice(0, at)} ${item}${text.slice(at)}`;
  }
  if (groupOf(slot) === "about") return appendToIntro(text, item);
  if (groupOf(slot) === "practical") {
    const thanks = locate("thanks");
    return thanks ? insertParagraphBefore(text, thanks.at, item) : insertParagraph(text, item);
  }
  return insertParagraph(text, item);
}

/** The whole e-mail: the AI's part plus every fixed sentence that applies (or only `only`, for restoreFixed). */
function assemble(core: string, facts: EmailFacts, language: EmailLanguage, only?: Slot[]): string {
  let text = core;
  const about = composeGroup("about", facts, language, only);
  if (about) text = appendToIntro(text, about);
  const practical = composeGroup("practical", facts, language, only);
  if (practical) text = insertParagraph(text, practical);
  const thanks = composeGroup("thanks", facts, language, only);
  if (thanks) text = insertParagraph(text, thanks);
  return text;
}

export function assembleEmail(core: string, facts: EmailFacts, language: EmailLanguage): string {
  return assemble(core, facts, language);
}

export type ChangeResult = { text: string; missing: boolean };

// A place that wasn't in the draft yet: the about sentences after the AI's paragraph, the practical
// paragraph before the last line, the last line before the closing.
function insertGroup(text: string, group: Group, block: string, facts: EmailFacts, language: EmailLanguage): string {
  if (group === "about") return appendToIntro(text, block);
  if (group === "practical") {
    const thanks = composeGroup("thanks", facts, language);
    const at = thanks ? text.indexOf(thanks) : -1;
    return at >= 0 ? insertParagraphBefore(text, at, block) : insertParagraph(text, block);
  }
  return insertParagraph(text, block);
}

/** Applies a change of tips, hobbies or contact details to one draft, keeping everything the student wrote.
 *  Each place is swapped as a whole while the student hasn't changed it; once they have, only the sentences
 *  that can still be found change. `missing` is true when a sentence to remove or change wasn't found. */
export function updateEmail(text: string, before: EmailFacts, after: EmailFacts, language: EmailLanguage): ChangeResult {
  let result = text, missing = false;
  // Where another slot's sentence stands now (old or new wording, whichever is in the text), or null.
  const locate = (slot: Slot) => {
    for (const item of [sentence(slot, after, language), sentence(slot, before, language)]) {
      if (item && result.includes(item)) return { at: result.indexOf(item), end: result.indexOf(item) + item.length };
    }
    return null;
  };
  for (const group of GROUP_NAMES) {
    const old = composeGroup(group, before, language), next = composeGroup(group, after, language);
    if (old === next) continue;
    if (old && result.includes(old)) {
      result = next ? result.replace(old, () => next) : removeSentence(result, old);
      continue;
    }
    if (!old && next) {
      result = insertGroup(result, group, next, after, language);
      continue;
    }
    // The student rewrote this place: change what can still be found, sentence by sentence.
    for (const slot of GROUPS[group]) {
      const oldItem = sentence(slot, before, language), nextItem = sentence(slot, after, language);
      if (oldItem === nextItem) continue;
      if (oldItem && result.includes(oldItem)) {
        result = nextItem ? result.replace(oldItem, () => nextItem) : removeSentence(result, oldItem);
        continue;
      }
      if (oldItem) missing = true;
      if (nextItem) result = insertSlot(result, slot, nextItem, locate);
    }
  }
  return { text: result, missing };
}

/** For "Update translation": takes the fixed sentences out before the text goes to the AI. */
export function stripFixed(text: string, facts: EmailFacts, language: EmailLanguage): { text: string; slots: Slot[] } {
  let result = text;
  const slots: Slot[] = [];
  for (const group of GROUP_NAMES) {
    const block = composeGroup(group, facts, language);
    if (block && result.includes(block)) {
      result = removeSentence(result, block);
      slots.push(...GROUPS[group]);
      continue;
    }
    for (const slot of GROUPS[group]) {
      const item = sentence(slot, facts, language);
      if (item && result.includes(item)) {
        result = removeSentence(result, item);
        slots.push(slot);
      }
    }
  }
  return { text: tidy(result).trim(), slots };
}

/** …and puts them back, in the other language, after the AI translated the rest. */
export function restoreFixed(text: string, slots: Slot[], facts: EmailFacts, language: EmailLanguage): string {
  return assemble(text, facts, language, slots);
}
