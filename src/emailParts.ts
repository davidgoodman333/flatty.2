// The fixed sentences of the application e-mail, in both e-mail languages. The local AI writes only the
// greeting, the paragraph about the student and the closing (/api/generate with parts "core"); these
// sentences are added here, so dates and contact details are always exact, the contact details never go
// to the AI, and ticking a tip changes both language versions at once without rewriting the draft.
// What goes in follows the landlord interview (E01): who you are (hobbies, having lived in a shared flat),
// move-in date and a long stay, permit and bank account, non-smoker and no pets, contact details, coming
// to the viewing, and a guarantor only with an explanation. The tone is relaxed and friendly on purpose.
import type { EmailLanguage } from "./api";

export type TipKey = "stay" | "nonSmoker" | "noPets" | "working" | "guarantor" | "inPerson" | "flatshare";
export type Contact = { phone: string; email: string };

export type EmailFacts = {
  tips: string[];
  hobbies: string[]; // HOBBIES keys
  contact: Contact | null;
  neededFrom: string;
  neededUntil: string;
  viewingPerson: boolean; // someone can attend viewings on the student's behalf (profile)
  hasGuarantor: boolean; // profile; the guarantor tip is offered only then
  permit: string; // Swiss residence permit: "yes" | "no" | "" (profile)
  bank: string; // Swiss bank account: "yes" | "no" | "" (profile)
};

// Hobby chips: the label, then the word in the English and the German sentence.
export const HOBBIES: [string, string, string, string][] = [
  ["cooking", "Cooking", "cooking", "Kochen"],
  ["reading", "Reading", "reading", "Lesen"],
  ["travelling", "Travelling", "travelling", "Reisen"],
  ["hiking", "Hiking", "hiking", "Wandern"],
  ["sports", "Sports", "sports", "Sport"],
  ["music", "Music", "music", "Musik"],
];

// One slot is one sentence. Three places in the e-mail:
//   about     – at the end of the paragraph about the student (after the AI's text)
//   practical – one paragraph before the closing
//   thanks    – the last line before the closing
type Slot = "flatshare" | "hobbies" | "stay" | "swiss" | "home" | "working" | "guarantor" | "contact" | "viewing" | "thanks";
const GROUPS: Record<"about" | "practical" | "thanks", Slot[]> = {
  about: ["flatshare", "hobbies"],
  practical: ["stay", "swiss", "home", "working", "guarantor", "contact", "viewing"],
  thanks: ["thanks"],
};
const ORDER: Slot[] = [...GROUPS.about, ...GROUPS.practical, ...GROUPS.thanks];
const groupOf = (slot: Slot) => (GROUPS.about.includes(slot) ? "about" : GROUPS.practical.includes(slot) ? "practical" : "thanks");

const has = (facts: EmailFacts, tip: TipKey) => facts.tips.includes(tip);

const formatDate = (iso: string, language: EmailLanguage) => {
  const date = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(language === "German" ? "de-CH" : "en-GB", { day: "numeric", month: "long", year: "numeric" });
};

const list = (items: string[], german: boolean) =>
  items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")}${german ? " und " : " and "}${items[items.length - 1]}`;

const DOCUMENTS = {
  English: "I can send you my documents (ID and proof of enrolment) if you need them",
  German: "meine Unterlagen (Ausweis und Immatrikulationsbestätigung) schicke ich Ihnen gerne, wenn Sie sie brauchen",
};

function sentence(slot: Slot, facts: EmailFacts, language: EmailLanguage): string | null {
  const german = language === "German";
  switch (slot) {
    case "flatshare":
      if (!has(facts, "flatshare")) return null;
      return german
        ? "Ich habe auch schon in einer WG gewohnt, also weiss ich wie das Zusammenleben funktioniert und packe gerne mit an."
        : "I've also lived in a shared flat before, so I know how living together works and I'm happy to do my part.";
    case "hobbies": {
      const words = HOBBIES.filter(([key]) => facts.hobbies.includes(key)).map(([, , english, germanWord]) => (german ? germanWord : english));
      if (!words.length) return null;
      return german ? `In meiner Freizeit mag ich ${list(words, true)}.` : `In my free time I really like ${list(words, false)}.`;
    }
    case "stay": {
      if (!has(facts, "stay")) return null;
      const from = facts.neededFrom ? formatDate(facts.neededFrom, language) : "";
      const until = facts.neededUntil ? formatDate(facts.neededUntil, language) : "";
      if (from && until) return german ? `Ich suche etwas vom ${from} bis zum ${until}.` : `I'm looking for a place from ${from} until ${until}.`;
      if (until) return german ? `Ich suche etwas bis zum ${until}.` : `I'm looking for a place until ${until}.`;
      if (from) return german ? `Ich könnte ab dem ${from} einziehen und würde gerne länger bleiben.` : `I could move in from ${from} and I'd like to stay long-term.`;
      return german ? "Ich suche etwas für länger." : "I'm looking for somewhere to stay long-term.";
    }
    case "swiss": {
      // From the profile, not a tip: E01 counted a permit "much more" and a bank account "more".
      const permit = facts.permit, bank = facts.bank;
      if (permit === "yes" && bank === "yes") return german ? "Eine Aufenthaltsbewilligung und ein Schweizer Bankkonto habe ich auch schon, das ist also alles geregelt." : "I do already have a residence permit and a Swiss bank account, so that part's all sorted.";
      if (permit === "yes" && bank === "no") return german ? "Eine Aufenthaltsbewilligung habe ich schon, ein Schweizer Bankkonto noch nicht." : "I do already have a residence permit, just not a Swiss bank account yet.";
      if (permit === "no" && bank === "yes") return german ? "Ein Schweizer Bankkonto habe ich schon, die Aufenthaltsbewilligung noch nicht." : "I do already have a Swiss bank account, just not the residence permit yet.";
      if (permit === "no" && bank === "no") return german ? "Eine Aufenthaltsbewilligung und ein Schweizer Bankkonto habe ich noch nicht." : "I don't have a residence permit or a Swiss bank account yet.";
      if (permit === "yes") return german ? "Eine Aufenthaltsbewilligung habe ich auch schon." : "I do already have a residence permit.";
      if (bank === "yes") return german ? "Ein Schweizer Bankkonto habe ich auch schon." : "I do already have a Swiss bank account.";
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
      return german ? "Neben dem Studium arbeite ich auch noch." : "Next to my studies I also have a job.";
    case "guarantor":
      if (!has(facts, "guarantor") || !facts.hasGuarantor) return null;
      return german
        ? "Falls es hilft, kann auch eine Person mit Wohnsitz in der Schweiz für mich bürgen."
        : "If it helps, I also have a guarantor living in Switzerland who can co-sign the lease.";
    case "contact": {
      const phone = facts.contact?.phone.trim() ?? "", email = facts.contact?.email.trim() ?? "";
      if (phone && email) return german ? `Sie erreichen mich jederzeit unter ${phone} oder per E-Mail an ${email}.` : `You can reach me anytime at ${phone} or by e-mail at ${email}.`;
      if (phone) return german ? `Sie erreichen mich jederzeit unter ${phone}.` : `You can reach me anytime at ${phone}.`;
      if (email) return german ? `Sie erreichen mich jederzeit per E-Mail an ${email}.` : `You can reach me anytime by e-mail at ${email}.`;
      return null;
    }
    case "viewing":
      // A viewing is offered only if someone can actually come; otherwise just the documents.
      if (has(facts, "inPerson")) {
        return german
          ? `Ich würde sehr gerne persönlich zu einer Besichtigung vorbeikommen, wann immer es Ihnen passt, und ${DOCUMENTS.German}.`
          : `I'd love to come by for a viewing in person whenever it suits you, and ${DOCUMENTS.English}.`;
      }
      if (facts.viewingPerson) {
        return german
          ? `Falls ich selbst nicht kommen kann, kann eine Vertrauensperson die Besichtigung für mich machen, und ${DOCUMENTS.German}.`
          : `If I can't make it myself, someone I trust can come to the viewing for me, and ${DOCUMENTS.English}.`;
      }
      return german ? "Meine Unterlagen (Ausweis und Immatrikulationsbestätigung) schicke ich Ihnen gerne, wenn Sie sie brauchen." : `${DOCUMENTS.English}.`;
    case "thanks":
      return german ? "Vielen Dank, dass Sie meine Anfrage berücksichtigen, ich freue mich von Ihnen zu hören!" : "Thank you for your consideration, I hope to hear from you soon!";
  }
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
  const pick = (slots: Slot[]) => slots.filter((slot) => !only || only.includes(slot)).map((slot) => sentence(slot, facts, language)).filter((item): item is string => Boolean(item));
  let text = core;
  const about = pick(GROUPS.about);
  if (about.length) text = appendToIntro(text, about.join(" "));
  const practical = pick(GROUPS.practical);
  if (practical.length) text = insertParagraph(text, practical.join(" "));
  const thanks = pick(GROUPS.thanks);
  if (thanks.length) text = insertParagraph(text, thanks.join(" "));
  return text;
}

export function assembleEmail(core: string, facts: EmailFacts, language: EmailLanguage): string {
  return assemble(core, facts, language);
}

export type ChangeResult = { text: string; missing: boolean };

/** Applies a change of tips, hobbies or contact details to one draft, keeping everything the student wrote.
 *  `missing` is true when a sentence to remove or change wasn't found (the student edited it). */
export function updateEmail(text: string, before: EmailFacts, after: EmailFacts, language: EmailLanguage): ChangeResult {
  let result = text, missing = false;
  // Where another slot's sentence stands now (old or new wording, whichever is in the text), or null.
  const locate = (slot: Slot) => {
    for (const item of [sentence(slot, after, language), sentence(slot, before, language)]) {
      if (item && result.includes(item)) return { at: result.indexOf(item), end: result.indexOf(item) + item.length };
    }
    return null;
  };
  for (const slot of ORDER) {
    const old = sentence(slot, before, language), next = sentence(slot, after, language);
    if (old === next) continue;
    if (old && result.includes(old)) {
      result = next ? result.replace(old, () => next) : removeSentence(result, old);
      continue;
    }
    if (old) missing = true;
    if (next) result = insertSlot(result, slot, next, locate);
  }
  return { text: result, missing };
}

/** For "Update translation": takes the fixed sentences out before the text goes to the AI. */
export function stripFixed(text: string, facts: EmailFacts, language: EmailLanguage): { text: string; slots: Slot[] } {
  let result = text;
  const slots: Slot[] = [];
  for (const slot of ORDER) {
    const item = sentence(slot, facts, language);
    if (item && result.includes(item)) {
      result = removeSentence(result, item);
      slots.push(slot);
    }
  }
  return { text: tidy(result).trim(), slots };
}

/** …and puts them back, in the other language, after the AI translated the rest. */
export function restoreFixed(text: string, slots: Slot[], facts: EmailFacts, language: EmailLanguage): string {
  return assemble(text, facts, language, slots);
}
