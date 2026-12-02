// Texts shared with the web app's listing page (src/App.tsx), so that both say the same thing.
// If you change one there, change it here too.
import type { Reason } from "../../../src/api";

export const WEIGHTS_NOTE = "How much each point counts is Flatty's own assumption. It is not yet checked against real replies.";
export const SHARES_NOTE = "Each percentage is how much that point counts. Together they make 100%. + raises your chance, − lowers it.";
export const REPLY_NOTE = "Flatty’s estimate of the chance that this landlord replies to you. From 50% it counts as likely.";
export const NO_REASONS = "Nothing in this listing or your profile raises or lowers your reply chance.";
export const WISHES_NOTE = "Read from the listing text by Flatty’s local AI. Check the original listing if a point matters to you.";
export const WISH_UNKNOWN = "Not in your profile, so it isn’t part of your reply chance.";

export const signedShare = (reason: Reason) => `${reason.tone === "warn" ? "−" : "+"}${reason.share}%`;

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
