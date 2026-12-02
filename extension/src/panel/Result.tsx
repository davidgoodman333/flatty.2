// What Flatty says about the listing: the same facts and wording as the web app's listing page.
import type { ReactNode } from "react";
import type { Apartment } from "../../../src/api";
import Icon from "../../../src/Icon";
import {
  NO_REASONS, REPLY_NOTE, REPLY_NOTE_LEVEL_ONLY, SIGNS_NOTE, WEIGHTS_NOTE, WISHES_NOTE, WISH_UNKNOWN,
  riskAdvice, riskHeadline, riskLevel, riskTextNote, signedShare,
} from "./wording";

/** `titleEngine`: who wrote the English title (from /api/translate-title: a model name, or "template" for
 * the glossary); null while it is still being translated; "" if the translation failed and the card's
 * own title is shown. `levelOnly`: a user-test participant in group B, who sees only the reply level, as in the
web app. `children`: the e-mail draft, shown last. */
type Props = { listing: Apartment; titleEngine: string | null; pageUrl: string; siteName: string; levelOnly: boolean; children?: ReactNode };

function titleLabel(listing: Apartment, engine: string | null): string {
  if (engine === null) return "Translating the title…";
  if (!engine) return "";
  const unchanged = !listing.originalTitle || listing.originalTitle.trim().toLowerCase() === listing.title.trim().toLowerCase();
  if (engine === "template") {
    // The glossary knows Swiss rental words and phrases (backend/app/translations.py), not whole
    // sentences. A French title it can't fully translate comes back unchanged.
    if (unchanged) return listing.language && listing.language !== "English" ? "Not translated: the local AI is off and Flatty’s glossary doesn’t know these words" : "";
    return "Translated with Flatty’s glossary (the local AI is off), so it can be rough";
  }
  return unchanged ? "" : "Translated by Flatty’s local AI";
}

// Flatty's rent comparison uses listings around Bern, and its travel time is estimated from the
// straight-line distance (backend/app/geo.py). Far from Bern, both are rough, so the panel says so.
const FAR_FROM_BERN_MINUTES = 60;

export default function Result({ listing, titleEngine, pageUrl, siteName, levelOnly, children }: Props) {
  const risk = riskLevel(listing.risk);
  const showOriginal = listing.originalTitle && listing.originalTitle.trim().toLowerCase() !== listing.title.trim().toLowerCase();
  const label = titleLabel(listing, titleEngine);
  const facts = [listing.rent && `${listing.rent} / month`, listing.meta, listing.area].filter(Boolean).join(" · ");

  return (
    <div className="result">
      <header className="listing-head">
        <span className="step-code">THE LISTING</span>
        <h1>{listing.title}</h1>
        {showOriginal && <p className="original">Original {listing.language === "German" ? "German " : ""}title: “{listing.originalTitle}”</p>}
        {label && <p className="engine-note">{label}</p>}
        {facts && <p className="facts">{facts}</p>}
        {(listing.commuteMinutes ?? 0) > FAR_FROM_BERN_MINUTES && (
          <p className="note far">
            Far from Bern. Flatty compares the rent with listings around Bern and estimates the travel time from the
            distance, so check the price comparison and the commute yourself.
          </p>
        )}
        <a className="detail-link" href={listing.url || pageUrl} rel="noreferrer" target="_blank">View the original listing on {siteName} ↗</a>
      </header>

      <section className={`score-panel reply-${listing.replyLevel}`}>
        <span className="step-code">WILL THE LANDLORD REPLY?</span>
        <div className="score-row">
          <h2>{listing.replyLabel}.</h2>
          {!levelOnly && <div className="score-box"><strong>{Math.round(listing.replyScore * 100)}</strong><span>%</span></div>}
        </div>
        <p>{levelOnly ? REPLY_NOTE_LEVEL_ONLY : REPLY_NOTE}</p>
      </section>
      {!levelOnly && <section className="card">
        <h2>What affects your reply chance</h2>
        {listing.reasons.length > 0 ? (
          <>
            <p className="fit-empty">{SIGNS_NOTE}</p>
            <div className="fit-list">
              {listing.reasons.map((reason) => (
                <div key={reason.title}>
                  {reason.tone === "warn" ? <span className="fit-icon warn">!</span> : <span className="fit-icon yes"><Icon name={reason.icon} size={15} /></span>}
                  <p><strong>{reason.title}</strong><small>{reason.detail}</small></p>
                  <span aria-label={reason.tone === "warn" ? "Lowers your chance" : "Raises your chance"} className={`share ${reason.tone}`}>{signedShare(reason)}</span>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="fit-empty">{NO_REASONS}</p>
        )}
        <p className="fit-empty">{WEIGHTS_NOTE}</p>
      </section>}

      <section className={`risk-panel ${risk.tone}`}>
        <div className="risk-top">
          <div className="risk-score"><span>AI RISK SCORE</span><strong>{listing.risk}<small>%</small></strong></div>
          <span className="risk-status">{risk.label}</span>
        </div>
        <h2>{riskHeadline(listing.risk, listing.riskFlags.length)}</h2>
        <p className="muted">{riskAdvice(listing.risk)}</p>
        {listing.riskFlags.length > 0 && (
          <>
            <span className="breakdown-label">Raises the risk</span>
            <ul className="risk-flags">{listing.riskFlags.map((flag) => <li key={flag}>{flag}</li>)}</ul>
          </>
        )}
        {(listing.riskPositives?.length ?? 0) > 0 && (
          <>
            <span className="breakdown-label">Lowers the risk</span>
            <ul className="risk-flags positive">{listing.riskPositives?.map((item) => <li key={item}>{item}</li>)}</ul>
          </>
        )}
        {listing.riskText !== null && listing.riskText !== undefined && <p className="risk-text-note">{riskTextNote(listing.riskText, listing.riskTextEvidence)}</p>}
        <div className="risk-meter" aria-label={`${listing.risk}% risk`}><span style={{ width: `${listing.risk}%` }} /></div>
      </section>

      {(listing.wishes?.length ?? 0) > 0 && (
        <section className="card">
          <span className="step-code">WHO THEY’RE LOOKING FOR</span>
          <div className="fit-list">
            {listing.wishes?.map((wish) => (
              <div key={`${wish.topic}-${wish.title}`}>
                {wish.fit === "yes" ? <span className="fit-icon yes"><Icon name="check" size={15} /></span>
                  : wish.fit === "no" ? <span className="fit-icon warn">!</span>
                  : <span className="fit-icon unknown">?</span>}
                <p>
                  <strong>{wish.title}</strong>
                  <small>{wish.strength === "required" ? "Required" : "Preferred"} · “{wish.quote}”</small>
                  {wish.fit === "unknown" && <small>{WISH_UNKNOWN}</small>}
                </p>
              </div>
            ))}
          </div>
          <p className="fit-empty">{WISHES_NOTE}</p>
        </section>
      )}

      {(listing.notes?.length ?? 0) > 0 && (
        <section className="card">
          <span className="step-code">COMPARED WITH YOUR PREFERENCES</span>
          <div className="fit-list">
            {listing.notes?.map((note) => (
              <div key={note.title}>
                {note.tone === "warn" ? <span className="fit-icon warn">!</span> : <span className="fit-icon yes"><Icon name={note.icon} size={15} /></span>}
                <p><strong>{note.title}</strong><small>{note.detail}</small></p>
              </div>
            ))}
          </div>
        </section>
      )}

      {children}
    </div>
  );
}
