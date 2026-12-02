// Messages between the content script, the side panel and the service worker, and the shapes they carry.
import type { Apartment, Profile } from "../../src/api";
import type { SiteKey } from "./sites";

/** The listing's facts as read from the page (text sites only). Every field may be missing. */
export type ListingFields = {
  title: string | null;
  rent: number | null;
  rooms: number | null;
  surface: number | null;
  address: string | null;
  description: string | null;
};

/** What the student asked Flatty to check: read from the page only after their click. */
export type Capture = {
  site: SiteKey;
  pageUrl: string;
  capturedAt: string;
  fields?: ListingFields; // text sites; Flatfox goes as its link
  notes?: string[]; // what the student should know about how the page was read
};

/** Content script → service worker, on page load and on every change of path: an earlier capture is stale. */
export type PageStateMessage = { type: "flatty:page-state"; site: SiteKey | null; isListing: boolean };
/** Content script → service worker: the student clicked "Check with Flatty". Opens the panel. */
export type CaptureMessage = { type: "flatty:capture"; capture: Capture };
/** Side panel → content script: read the listing now (the student clicked "Check this listing" in the panel). */
export type CaptureRequestMessage = { type: "flatty:capture-request" };
/** Side panel → service worker: one call to the Flatty back-end. */
export type ApiMessage = { type: "flatty:api"; request: ApiRequest };

export type Message = PageStateMessage | CaptureMessage | CaptureRequestMessage | ApiMessage;

export type EmailLanguage = "English" | "German";

export type ApiRequest =
  | { op: "health" }
  | { op: "me" }
  | { op: "checkLink"; profile: Profile; url?: string; text?: string }
  | { op: "translateTitle"; title: string }
  | { op: "generate"; listing: Apartment; profile: Profile; language: EmailLanguage }
  | { op: "translateEmail"; text: string; source: EmailLanguage; target: EmailLanguage; listing: { title: string; originalTitle?: string } };

export type Health = { ok: boolean; listings: number; llm: { model: string; available: boolean } };
export type Me = {
  user: { email: string; profile: Profile | null } | null;
  private: boolean;
  inviteRequired: boolean;
  siteGate?: boolean;
  /** User test (backend/app/tester_codes.py): group B sees only the reply level. */
  tester?: { id: string; group: "A" | "B" } | null;
};
export type TitleTranslation = { title: string; originalTitle: string; engine: string };
export type Draft = { text: string; engine: string; language?: EmailLanguage };

export type ApiResults = {
  health: Health;
  me: Me;
  checkLink: { listing: Apartment };
  translateTitle: TitleTranslation;
  generate: Draft;
  translateEmail: Draft;
};

/** unreachable: no answer, or not Flatty's answer; timeout: no answer in time; api: Flatty said no. */
export type ApiFailure = { kind: "unreachable" | "timeout" | "api"; base: string; status?: number; code?: string; message: string };
export type ApiResponse<T> = { ok: true; base: string; data: T } | { ok: false; error: ApiFailure };

/** The student's state of a tab, kept in chrome.storage.session (memory only, cleared when Chrome quits). */
export type PageState = { site: SiteKey | null; isListing: boolean };
