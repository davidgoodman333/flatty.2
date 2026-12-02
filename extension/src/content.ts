// Flatty content script: one "Check with Flatty" button on a listing page, inside a Shadow DOM so that
// neither the site's styles nor ours leak across.
//
// Until the student clicks, it reads only the page's address (is this a single listing?), never the
// listing. It doesn't run on search results, reads one listing per click, and never fetches anything.
import { EXTRACTORS } from "./extractors";
import type { Capture, CaptureMessage, Message, PageStateMessage } from "./messages";
import { siteForHost, type Site } from "./sites";

const site: Site | null = siteForHost(location.hostname);

const isListingPage = () => !!site && site.isListingPath(location.pathname);

/** Reads the listing the student is looking at. Called only after their click.
 * Flatfox: only the address (the back-end reads the listing from Flatfox's API). Homegate,
 * ImmoScout24, WG-Zimmer: the listing's facts and text from this page, shown to the student for
 * checking before anything is sent. Their addresses are never sent for the back-end to open. */
function capture(): Capture | null {
  if (!site || !isListingPage()) return null;
  const pageUrl = `${location.origin}${location.pathname}`; // without tracking parameters
  const captured: Capture = { site: site.key, pageUrl, capturedAt: new Date().toISOString() };
  const extract = EXTRACTORS[site.key];
  if (site.sends === "text" && extract) {
    const { fields, notes } = extract({ url: new URL(location.href), doc: document });
    captured.fields = fields;
    captured.notes = notes;
  }
  return captured;
}

const STYLE = `
  :host { all: initial; }
  .wrap { position: fixed; right: 20px; bottom: 20px; z-index: 2147483647; display: flex; flex-direction: column;
          align-items: flex-end; gap: 8px; font: 600 14px/1.3 Manrope, system-ui, -apple-system, sans-serif; }
  button { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border: 0; background: #e55242; color: #fff9f3;
           font: inherit; font-weight: 700; cursor: pointer; box-shadow: 3px 3px 0 #ffc857; }
  button:focus-visible { outline: 2px solid #4c2730; outline-offset: 2px; }
  .mark { display: grid; width: 20px; height: 20px; place-items: center; background: #fff9f3; color: #e55242; font-size: 13px; }
  .hint { max-width: 260px; margin: 0; padding: 8px 10px; border: 1px solid #ead9d5; background: #fff9f3; color: #4c2730; font-weight: 500; }
  .hint[hidden] { display: none; }
`;

let host: HTMLElement | null = null;

function mount() {
  host = document.createElement("flatty-check");
  const shadow = host.attachShadow({ mode: "closed" });
  shadow.innerHTML = `<style>${STYLE}</style>
    <div class="wrap">
      <p class="hint" role="status" hidden></p>
      <button type="button"><span class="mark" aria-hidden="true">⌂</span>Check with Flatty</button>
    </div>`;
  const hint = shadow.querySelector<HTMLElement>(".hint")!;
  const say = (text: string) => {
    hint.textContent = text;
    hint.hidden = !text;
  };
  shadow.querySelector("button")!.addEventListener("click", () => {
    say("");
    const listing = capture();
    if (!listing) return;
    try {
      const message: CaptureMessage = { type: "flatty:capture", capture: listing };
      chrome.runtime.sendMessage(message, (result?: { ok: boolean }) => {
        if (chrome.runtime.lastError || !result?.ok) say("Click the Flatty icon in the toolbar to see the result.");
      });
    } catch {
      say("Flatty was updated. Reload this page to use it.");
    }
  });
  document.documentElement.append(host);
}

// Tell the service worker whether this tab shows a listing, so the panel knows what to offer. Sent when
// the page loads and whenever its path changes; either way, an earlier check in this tab is out of date.
let lastPath = "";
function update() {
  const wanted = isListingPage();
  if (wanted && !host) mount();
  if (!wanted && host) {
    host.remove();
    host = null;
  }
  const path = `${location.origin}${location.pathname}`;
  if (path !== lastPath) {
    lastPath = path;
    const message: PageStateMessage = { type: "flatty:page-state", site: site?.key ?? null, isListing: wanted };
    try {
      void chrome.runtime.sendMessage(message).catch(() => undefined);
    } catch {
      // the extension was reloaded; this old copy of the script stays quiet
    }
  }
}

// The panel's own "Check this listing" button asks this script to read the page.
chrome.runtime.onMessage.addListener((message: Message, _sender, sendResponse) => {
  if (message?.type !== "flatty:capture-request") return false;
  sendResponse(capture());
  return false;
});

// Sites that change pages without reloading: check the address again after each navigation.
update();
window.addEventListener("popstate", update);
setInterval(update, 1000);
