// "Apply": the application e-mail, as in the web app (src/App.tsx, startApplication). Both languages are
// requested at once from /api/generate, the listing's language first, with the card exactly as Flatty
// returned it except for the local AI's English title. The student can edit a version; "Update
// translation" then rewrites the other one with the local AI (/api/translate-email).
import { useEffect, useRef, useState } from "react";
import type { Apartment, Profile } from "../../../src/api";
import { DRAFT_EMAIL_AUTOMATICALLY } from "../config";
import type { ApiFailure, EmailLanguage } from "../messages";
import { api, failureOf } from "./api";
import ErrorBox from "./ErrorBox";
import { APPLY_HINT, EDIT_HINT, LANGUAGE_HINT, NAME_HINT, engineNote } from "./wording";

type Draft = { text: string; engine: string; edited?: boolean };
/** `titleReady`: the English title has arrived (the e-mail names the listing's title). */
type Props = { listing: Apartment; profile: Profile; siteName: string; titleReady: boolean };

const LANGUAGES: [EmailLanguage, string][] = [["English", "English"], ["German", "Deutsch"]];
const other = (language: EmailLanguage): EmailLanguage => (language === "German" ? "English" : "German");

export default function EmailDraft({ listing, profile, siteName, titleReady }: Props) {
  const [open, setOpen] = useState(false);
  const [failure, setFailure] = useState<ApiFailure | null>(null);
  const [emails, setEmails] = useState<Partial<Record<EmailLanguage, Draft>>>({});
  const [language, setLanguage] = useState<EmailLanguage>("English");
  const [stale, setStale] = useState<EmailLanguage | null>(null);
  const [translating, setTranslating] = useState(false);
  const [notice, setNotice] = useState("");
  const [copied, setCopied] = useState(false);
  const request = useRef(0); // a newer request (or closing) drops answers still on their way

  const start = async () => {
    started.current = true;
    const id = ++request.current;
    const first: EmailLanguage = listing.language === "German" ? "German" : "English";
    setOpen(true);
    setFailure(null);
    setLanguage(first);
    setEmails({});
    setStale(null);
    setNotice("");
    setCopied(false);
    await Promise.all([first, other(first)].map(async (item) => {
      try {
        const draft = await api({ op: "generate", listing, profile, language: item });
        if (id === request.current) setEmails((current) => ({ ...current, [item]: { text: draft.text, engine: draft.engine } }));
      } catch (error) {
        if (id !== request.current) return;
        request.current++; // one failure is enough: show it once
        setOpen(false);
        setFailure(failureOf(error)); // listing_inactive, not reachable, time-out, …
      }
    }));
  };

  const started = useRef(false);
  useEffect(() => {
    if (DRAFT_EMAIL_AUTOMATICALLY && titleReady && !started.current) void start(); // once per result (see config.ts)
  }, [titleReady]);

  const close = () => {
    request.current++;
    setOpen(false);
    setEmails({});
    setStale(null);
    setTranslating(false);
    setNotice("");
  };

  const edit = (text: string) => {
    setEmails((current) => ({ ...current, [language]: { text, engine: current[language]?.engine ?? "edited", edited: true } }));
    setStale(other(language));
    setCopied(false);
    setNotice("");
  };

  const updateTranslation = async () => {
    if (!stale) return;
    const source = other(stale);
    const text = emails[source]?.text.trim();
    if (!text) return;
    const id = ++request.current;
    setTranslating(true);
    setNotice("");
    try {
      const result = await api({ op: "translateEmail", text, source, target: stale, listing: { title: listing.title, originalTitle: listing.originalTitle } });
      if (id !== request.current) return;
      setEmails((current) => ({ ...current, [stale]: { text: result.text, engine: result.engine } }));
      setStale(null);
      setNotice(`The ${stale} version now includes your changes.`);
    } catch (error) {
      if (id !== request.current) return;
      const failure = failureOf(error);
      setNotice(failure.kind === "api" ? failure.message : "Flatty couldn't translate your changes right now. Try again, or edit the other version by hand.");
    } finally {
      if (id === request.current) setTranslating(false);
    }
  };

  const draft = emails[language];
  const ready = Boolean(emails.English && emails.German);

  const copy = async () => {
    if (!draft) return;
    try {
      await navigator.clipboard.writeText(draft.text);
      setCopied(true);
    } catch {
      setNotice("Copying didn't work. Select the text and copy it by hand.");
    }
  };

  if (failure) return <ErrorBox failure={failure} onDismiss={() => setFailure(null)} onRetry={() => void start()} />;

  if (!open) {
    return (
      <section className="card apply-box">
        <span className="step-code">LIKE THIS HOME?</span>
        <button className="primary apply-button" disabled={!titleReady} onClick={() => void start()} type="button">✉ Apply</button>
        <p className="muted small">{titleReady ? APPLY_HINT(siteName) : "Waiting for the English title…"}</p>
      </section>
    );
  }

  return (
    <section className="card email-card">
      <div className="email-head">
        <span className="step-code">EMAIL DRAFT</span>
        <button aria-label="Close the e-mail draft" className="link-button" onClick={close} type="button">Close</button>
      </div>
      <div className="email-tools">
        <div aria-label="Language of the e-mail" className="language-switch" role="group">
          {LANGUAGES.map(([item, label]) => (
            <button aria-pressed={language === item} className={language === item ? "active" : ""} key={item} onClick={() => { setLanguage(item); setCopied(false); }} type="button">
              {label}{stale === item && <span title="Doesn't include your latest changes yet"> •</span>}
            </button>
          ))}
        </div>
        {stale && (
          <button className="secondary small-button" disabled={translating || !ready} onClick={() => void updateTranslation()} type="button">
            {translating ? "Translating…" : "Update translation"}
          </button>
        )}
        <button className="primary small-button" disabled={!draft || translating} onClick={() => void copy()} type="button">{copied ? "Copied" : "Copy"}</button>
      </div>
      {!draft ? (
        <p className="muted">Writing with the local AI model…</p>
      ) : (
        <>
          {stale === language && (
            <p className="note">This version doesn’t include your changes to the {other(language)} version yet. Press “Update translation” to bring it up to date.</p>
          )}
          {stale && stale !== language && <p className="note">You changed this version. Press “Update translation” to rewrite the {stale} version with your changes.</p>}
          <textarea
            aria-label={`Your application e-mail in ${language}`}
            className="email-editor"
            onChange={(event) => edit(event.target.value)}
            readOnly={translating}
            rows={Math.max(10, draft.text.split("\n").length + 2)}
            spellCheck
            value={draft.text}
          />
        </>
      )}
      {notice && <p className="note" role="status">{notice}</p>}
      {copied && <p className="muted small">The {language} version is copied. Paste it into the message field on the listing page.</p>}
      <p className="muted small">{EDIT_HINT} {LANGUAGE_HINT(listing.language)}{profile.name.trim() ? "" : ` ${NAME_HINT}`}</p>
      {draft && <p className="engine-note">{engineNote(draft.engine, Boolean(draft.edited))}</p>}
    </section>
  );
}
