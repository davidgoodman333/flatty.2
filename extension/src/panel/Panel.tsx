// The Flatty side panel: "Check the listing I'm viewing".
//   no listing in this tab → a one-line hint;
//   a listing the student asked to check → what will be sent, and "Check";
//   checked → Flatty's result (English title, reply likelihood, scam risk, landlord wishes, notes) and
//             the application e-mail.
// The profile: the student's Flatty profile if they're logged in and have one, otherwise a short setup
// kept in this browser (chrome.storage.local).
import { useCallback, useEffect, useState } from "react";
import type { Apartment, Profile } from "../../../src/api";
import { BACKENDS, type BackendKey } from "../config";
import { listingText } from "../listingText";
import type { ApiFailure, Capture, CaptureRequestMessage, Health, ListingFields, Me } from "../messages";
import { SITE_NAMES, SITES } from "../sites";
import { getLocalProfile, getSettings, saveCapture, saveLocalProfile, saveSettings, type Settings as SettingsValue } from "../storage";
import { api, failureOf } from "./api";
import EmailDraft from "./EmailDraft";
import ErrorBox from "./ErrorBox";
import Preview from "./Preview";
import ProfileSetup from "./ProfileSetup";
import Result from "./Result";
import Settings from "./Settings";
import useActiveTab from "./useActiveTab";

// `fields`: what the student confirmed in the preview, kept so that "Try again" sends the same.
type CheckState =
  | { status: "checking"; fields?: ListingFields }
  | { status: "done"; listing: Apartment; titleEngine: string | null; fields?: ListingFields }
  | { status: "error"; failure: ApiFailure; fields?: ListingFields };

const siteName = (key: string) => SITES.find((site) => site.key === key)?.name ?? "the website";

export default function Panel() {
  const { tabId, page, capture } = useActiveTab();
  const [settings, setSettings] = useState<SettingsValue | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [health, setHealth] = useState<Health | ApiFailure | null>(null);
  const [me, setMe] = useState<Me | ApiFailure | null>(null);
  // One check per click on "Check with Flatty" (tab and time of the click), so switching tabs keeps results.
  const [checks, setChecks] = useState<Record<string, CheckState>>({});
  const [captureNote, setCaptureNote] = useState("");
  // The profile kept in this browser (undefined while loading) and whether its setup is open.
  const [localProfile, setLocalProfile] = useState<Profile | null | undefined>(undefined);
  const [editingProfile, setEditingProfile] = useState(false);

  useEffect(() => {
    void getSettings().then(setSettings);
    void getLocalProfile().then(setLocalProfile);
  }, []);

  const refreshBackend = useCallback(() => {
    setHealth(null);
    setMe(null);
    void api({ op: "health" }).then(setHealth, (error: unknown) => setHealth(failureOf(error)));
    void api({ op: "me" }).then(setMe, (error: unknown) => setMe(failureOf(error)));
  }, []);

  useEffect(() => {
    if (settings) refreshBackend();
  }, [settings, refreshBackend]);

  const changeBackend = (backend: BackendKey) => {
    const next = { ...settings, backend };
    setSettings(next);
    setChecks({}); // results came from the other back-end
    void saveSettings(next);
  };

  const session = me && !("kind" in me) ? me : null;
  const account = session?.user ?? null;
  // A logged-in student's Flatty profile comes first; otherwise the one set up in this browser.
  const profile: Profile | null = account?.profile ?? localProfile ?? null;
  const levelOnly = session?.tester?.group === "B";
  const needsSetup = session !== null && localProfile !== undefined && !account?.profile && (!localProfile || editingProfile);

  const saveProfile = (next: Profile) => {
    void saveLocalProfile(next);
    setLocalProfile(next);
    setEditingProfile(false);
    setChecks({}); // results were for the old profile
  };
  const checkKey = tabId !== null && capture ? `${tabId}|${capture.capturedAt}` : null;
  const check = checkKey ? checks[checkKey] : undefined;

  // `fields`: what the student confirmed in the preview (text sites). Without them: Flatfox, by link.
  const runCheck = async (target: Capture, key: string, fields?: ListingFields) => {
    if (!profile) return;
    const update = (state: CheckState) => setChecks((current) => ({ ...current, [key]: state }));
    update({ status: "checking", fields });
    let listing: Apartment;
    try {
      ({ listing } = await api(
        fields ? { op: "checkLink", profile, text: listingText(fields) } : { op: "checkLink", profile, url: target.pageUrl },
      ));
    } catch (error) {
      update({ status: "error", failure: failureOf(error), fields });
      return;
    }
    // Show the result at once with the card's title, then the local AI's English title.
    update({ status: "done", listing, titleEngine: null, fields });
    try {
      const translation = await api({ op: "translateTitle", title: listing.originalTitle || listing.title });
      update({ status: "done", listing: { ...listing, title: translation.title || listing.title }, titleEngine: translation.engine, fields });
    } catch {
      update({ status: "done", listing, titleEngine: "", fields });
    }
  };

  // The panel's own button, for when it was opened from the toolbar.
  const captureFromPanel = async () => {
    if (tabId === null) return;
    setCaptureNote("");
    try {
      const message: CaptureRequestMessage = { type: "flatty:capture-request" };
      const captured = (await chrome.tabs.sendMessage(tabId, message)) as Capture | null;
      if (captured) await saveCapture(tabId, captured);
      else setCaptureNote("This page isn't a single listing.");
    } catch {
      setCaptureNote("Flatty can't read this page yet. Reload the page, then try again.");
    }
  };

  if (!settings) return null;
  const backend = BACKENDS[settings.backend];

  return (
    <main className="panel">
      <header className="panel-head">
        <span className="brand"><span className="brand-mark" aria-hidden="true">⌂</span>Flatty</span>
        <button aria-expanded={showSettings} aria-label="Settings" className="icon-button" onClick={() => setShowSettings(!showSettings)} type="button">⚙</button>
      </header>
      {showSettings && <Settings backend={settings.backend} health={health} onChange={changeBackend} onRefresh={refreshBackend} />}

      {me === null && <p className="profile-line">Connecting to Flatty…</p>}
      {me && "kind" in me && <ErrorBox failure={me} onDismiss={refreshBackend} onRetry={refreshBackend} />}
      {session && (
        <p className="profile-line">
          {session.tester && `User test · session ${session.tester.id}. `}
          {account?.profile ? (
            <>Using your Flatty profile ({account.email}). <a href={backend.webApp} rel="noreferrer" target="_blank">Edit it in Flatty ↗</a></>
          ) : localProfile && !editingProfile ? (
            <>Using the profile saved in this browser. <button className="link-button" onClick={() => setEditingProfile(true)} type="button">Edit</button></>
          ) : null}
        </p>
      )}

      {needsSetup ? (
        <ProfileSetup initial={localProfile ?? null} onCancel={localProfile ? () => setEditingProfile(false) : undefined} onSave={saveProfile} />
      ) : check?.status === "done" && capture && profile ? (
        <Result levelOnly={levelOnly} listing={check.listing} pageUrl={capture.pageUrl} siteName={siteName(capture.site)} titleEngine={check.titleEngine}>
          <EmailDraft key={checkKey ?? ""} listing={check.listing} profile={profile} siteName={siteName(capture.site)} titleReady={check.titleEngine !== null} />
        </Result>
      ) : check?.status === "checking" ? (
        <section className="card checking" aria-live="polite">
          <span className="step-code">CHECKING</span>
          <h2>Flatty is reading this listing…</h2>
          <p className="muted">The local AI reads who the landlord is looking for. This can take up to a minute.</p>
        </section>
      ) : check?.status === "error" && capture && checkKey ? (
        <ErrorBox
          failure={check.failure}
          onDismiss={() => setChecks((current) => Object.fromEntries(Object.entries(current).filter(([key]) => key !== checkKey)))}
          onRetry={() => { refreshBackend(); void runCheck(capture, checkKey, check.fields); }}
        />
      ) : capture && checkKey ? (
        <Preview capture={capture} key={checkKey} onCheck={(fields) => void runCheck(capture, checkKey, fields)} siteName={siteName(capture.site)} />
      ) : page?.isListing && page.site ? (
        <section className="card">
          <h2>This is a listing on {siteName(page.site)}.</h2>
          <p className="muted">Flatty reads it only when you ask.</p>
          <div className="actions"><button className="primary" onClick={() => void captureFromPanel()} type="button">Check this listing</button></div>
          {captureNote && <p className="note">{captureNote}</p>}
        </section>
      ) : (
        <p className="hint">Open a single listing on {SITE_NAMES.slice(0, -1).join(", ")} or {SITE_NAMES.at(-1)}, then click “Check with Flatty”.</p>
      )}
    </main>
  );
}
