// Flatty service worker: the only part of the extension that talks to the Flatty back-end.
//
// - API calls from the side panel go out from here, to the back-end chosen in the settings, with the
//   back-end's cookies (developer password, log-in). The back-end only allows other origins for
//   localhost, and this extension's host permissions are what let these requests through.
// - A click on "Check with Flatty" in a page opens the side panel and hands it what the student
//   asked to check.
// Nothing here talks to any other server: no analytics, no error reporting.
import { BACKENDS, TIMEOUT_MS } from "./config";
import type { ApiFailure, ApiRequest, ApiResponse, Message } from "./messages";
import { isFlatfoxUrl } from "./sites";
import { getSettings, keys } from "./storage";

// The toolbar icon opens the panel too.
const openPanelOnActionClick = () => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => undefined);
};
chrome.runtime.onInstalled.addListener(openPanelOnActionClick);
chrome.runtime.onStartup.addListener(openPanelOnActionClick);

chrome.tabs.onRemoved.addListener((tabId) => {
  void chrome.storage.session.remove([keys.page(tabId), keys.capture(tabId)]);
});

chrome.runtime.onMessage.addListener((message: Message, sender, sendResponse) => {
  switch (message?.type) {
    case "flatty:capture": {
      const tabId = sender.tab?.id;
      if (tabId === undefined) return false;
      // Open first, before any await: the click on the page only counts as a user gesture for a moment.
      chrome.sidePanel.open({ tabId }).then(
        () => sendResponse({ ok: true }),
        () => sendResponse({ ok: false }), // the page then says to use the toolbar icon
      );
      void chrome.storage.session.set({ [keys.capture(tabId)]: message.capture });
      return true;
    }
    case "flatty:page-state": {
      const tabId = sender.tab?.id;
      if (tabId === undefined) return false;
      void chrome.storage.session.set({ [keys.page(tabId)]: { site: message.site, isListing: message.isListing } });
      void chrome.storage.session.remove(keys.capture(tabId)); // the tab shows another page now
      return false;
    }
    case "flatty:api":
      void callApi(message.request).then(sendResponse);
      return true;
    default:
      return false;
  }
});

// --- The API client -------------------------------------------------------------------------------

type Call = { method: "GET" | "POST"; path: string; body?: unknown; timeout: number };

function toCall(request: ApiRequest): Call | ApiFailure {
  switch (request.op) {
    case "health":
      return { method: "GET", path: "/api/health", timeout: TIMEOUT_MS.quick };
    case "me":
      return { method: "GET", path: "/api/auth/me", timeout: TIMEOUT_MS.quick };
    case "checkLink":
      // Links only for Flatfox. Homegate, ImmoScout24 and WG-Zimmer forbid automated reading, so their
      // listings go as text read in the student's browser, never as a link for the back-end to open.
      if (request.url !== undefined && !isFlatfoxUrl(request.url)) {
        return { kind: "api", base: "", code: "not_allowed", message: "Flatty only opens Flatfox links. For other sites it sends the text you see." };
      }
      return {
        method: "POST",
        path: "/api/check-link",
        body: request.url !== undefined ? { profile: request.profile, url: request.url } : { profile: request.profile, text: request.text },
        timeout: TIMEOUT_MS.check,
      };
    case "translateTitle":
      return { method: "POST", path: "/api/translate-title", body: { title: request.title }, timeout: TIMEOUT_MS.translate };
    case "generate":
      return {
        method: "POST",
        path: "/api/generate",
        body: { kind: "email", listing: request.listing, profile: request.profile, language: request.language },
        timeout: TIMEOUT_MS.generate,
      };
    case "translateEmail":
      // The student's edited e-mail in the other language (needs the local AI: 503 ai_offline without it).
      return {
        method: "POST",
        path: "/api/translate-email",
        body: { text: request.text, source: request.source, target: request.target, listing: request.listing },
        timeout: TIMEOUT_MS.generate,
      };
  }
}

// Chrome stops an idle service worker after about 30 seconds. An extension API call resets that timer,
// so one every 20 seconds keeps it alive while a slow request (the local AI) is still running.
let pending = 0;
let keepAlive: ReturnType<typeof setInterval> | undefined;
function track(running: boolean) {
  pending += running ? 1 : -1;
  if (pending > 0 && !keepAlive) keepAlive = setInterval(() => void chrome.runtime.getPlatformInfo(), 20_000);
  if (pending === 0 && keepAlive) {
    clearInterval(keepAlive);
    keepAlive = undefined;
  }
}

async function callApi(request: ApiRequest): Promise<ApiResponse<unknown>> {
  const base = BACKENDS[(await getSettings()).backend].url;
  const call = toCall(request);
  if ("kind" in call) return { ok: false, error: { ...call, base } };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), call.timeout);
  const fail = (error: Omit<ApiFailure, "base">): ApiResponse<unknown> => ({ ok: false, error: { ...error, base } });
  track(true);
  try {
    const response = await fetch(`${base}${call.path}`, {
      method: call.method,
      credentials: "include", // the developer-password and log-in cookies
      headers: { Accept: "application/json", ...(call.body === undefined ? {} : { "Content-Type": "application/json" }) },
      body: call.body === undefined ? undefined : JSON.stringify(call.body),
      signal: controller.signal,
    });
    const type = response.headers.get("content-type") ?? "";
    if (!type.includes("application/json")) {
      // Not Flatty answering: Vercel's error page while the team Mac is off, or a gateway time-out.
      const text = (await response.text()).slice(0, 300);
      if (response.status === 504 || /TIMEOUT/.test(text)) return fail({ kind: "timeout", status: response.status, message: "Flatty took too long to answer." });
      return fail({ kind: "unreachable", status: response.status, message: `Flatty didn't answer (HTTP ${response.status}).` });
    }
    const data: unknown = await response.json();
    if (!response.ok) {
      const detail = (data as { detail?: unknown }).detail;
      const { code, message } = typeof detail === "object" && detail ? (detail as { code?: string; message?: string }) : { code: undefined, message: undefined };
      return fail({ kind: "api", status: response.status, code: code ?? "error", message: message ?? String(detail ?? "Something went wrong.") });
    }
    return { ok: true, base, data };
  } catch {
    if (controller.signal.aborted) return fail({ kind: "timeout", message: `Flatty didn't answer within ${Math.round(call.timeout / 1000)} seconds.` });
    return fail({ kind: "unreachable", message: "Flatty isn't reachable." });
  } finally {
    clearTimeout(timer);
    track(false);
  }
}
