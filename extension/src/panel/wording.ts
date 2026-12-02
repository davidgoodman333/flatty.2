// Texts shared with the web app's listing page (src/App.tsx), so that both say the same thing.
// If you change one there, change it here too.
import type { Reason } from "../../../src/api";

export const WEIGHTS_NOTE = "How much each point counts is Flatty's own assumption. It is not yet checked against real replies.";
export const SIGNS_NOTE = "+ raises your chance, − lowers it.";
export const REPLY_NOTE = "Flatty’s estimate of the chance that this landlord replies to you. From 50% it counts as likely.";
// User test group B sees only the reply level (backend/app/tester_codes.py).
export const REPLY_NOTE_LEVEL_ONLY = "Flatty’s estimate of whether this landlord replies to you.";
export const NO_REASONS = "Nothing in this listing or your profile raises or lowers your reply chance.";
export const WISHES_NOTE = "Read from the listing text by Flatty’s local AI. Check the original listing if a point matters to you.";
export const WISH_UNKNOWN = "Not in your profile, so it isn’t part of your reply chance.";

// A point that raises the reply chance shows "+", one that lowers it "−". Since the team's change on
// 1 December 2026 (commit 2d2847e) the web app no longer shows how much each point counts, and the
// extension does the same (confirmed by the team on 2 December 2026 for the final version).
// `reason.share` still comes from the back-end.
export const signedShare = (reason: Reason) => (reason.tone === "warn" ? "−" : "+");

// The application e-mail ("Apply"), as in the web app.
export const APPLY_HINT = (site: string) => `Flatty drafts your application e-mail. Edit it, then copy it and send it on ${site}.`;
export const EDIT_HINT = "You can change anything in the draft: add, remove or rewrite.";
export const LANGUAGE_HINT = (listingLanguage: string | undefined) =>
  listingLanguage === "German"
    ? "This listing is written in German, so send the German version. The English one shows you what it says."
    : "Both versions say the same. Send the one in the landlord’s language.";
export const NAME_HINT = "Add your name to your profile to sign the e-mail.";
export const engineNote = (engine: string, edited: boolean) =>
  edited ? "Edited by you"
    : engine === "template" ? "Written from a template (local AI model not running)"
    : `Written by Flatty’s own AI model (${engine}), not a cloud service`;

export const riskLevel = (score: number) => {
  if (score < 25) return { label: "Low risk", tone: "low" };
  if (score < 55) return { label: "Medium risk", tone: "medium" };
  return { label: "High risk", tone: "high" };
};

export function riskHeadline(risk: number, flags: number): string {
  if (risk < 25) return flags ? "Looks fine, with minor points to check." : "No major warning signals found.";
  if (risk < 55) return "A few details need a closer look.";
  return "This listing shows several warning signals.";
}

export function riskAdvice(risk: number): string {
  if (risk < 25) return "The listing looks consistent, but always verify the landlord and never pay before viewing.";
  if (risk < 55) return "Ask for more photos and the exact address, and visit before you send documents or money.";
  return "Proceed carefully. Do not transfer money or share sensitive documents until the listing and landlord are verified.";
}

export function riskTextNote(riskText: number, evidence: number | null | undefined): string {
  return (evidence ?? 1) < 0.5
    ? "AI text analysis: too little text to judge, so Flatty assumes the average risk for the text part."
    : `AI text analysis: ${riskText}% scam-like wording. The other points above are added on top.`;
}
