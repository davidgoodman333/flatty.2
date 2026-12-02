// The Flatty back-ends the extension may talk to. Each must also be in manifest.json's host_permissions.
//
// Local is localhost, not 127.0.0.1: the browser keeps cookies per host name (not per port), and the
// web app runs at http://localhost:8443 (pnpm dev), so a log-in there only reaches the API as localhost.
// `webApp` is where the student logs in (locally the development front-end, see README.md "Run").
export const BACKENDS = {
  local: { label: "Local", url: "http://localhost:8000", webApp: "http://localhost:8443" },
  online: { label: "Online", url: "https://flatty2-vercel.vercel.app", webApp: "https://flatty2-vercel.vercel.app" },
} as const;

export type BackendKey = keyof typeof BACKENDS;
export const DEFAULT_BACKEND: BackendKey = "local";

// Team decision (30 Nov 2026): the application e-mail is written only when the student clicks
// "Draft an email", as in the web app, not automatically after every check. That saves the shared
// Mac's local AI two requests per check. To draft automatically instead, set this to true.
export const DRAFT_EMAIL_AUTOMATICALLY = false;

// How long the extension waits for each kind of request. Generous, because the local AI can take a
// while, especially online, where the team Mac answers through Vercel (which has its own time limit).
export const TIMEOUT_MS = {
  quick: 15_000, // health, who is logged in
  check: 120_000, // check-link: the local AI reads the landlord's wishes
  translate: 45_000, // translate-title
  generate: 150_000, // one application e-mail
} as const;
