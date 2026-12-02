// What will be sent to Flatty, before anything is sent.
//   Flatfox: its link (the back-end reads the listing from Flatfox's public listing data).
//   Homegate, ImmoScout24, WG-Zimmer: the facts and text read from the page, which the student can
//   correct or shorten. Only this text is sent, never the page's address.
import { useState } from "react";
import { listingText } from "../listingText";
import type { Capture, ListingFields } from "../messages";

type Props = { capture: Capture; siteName: string; onCheck: (fields?: ListingFields) => void };

type Draft = Record<keyof ListingFields, string>;

const toDraft = (fields: ListingFields): Draft => ({
  title: fields.title ?? "",
  rent: fields.rent?.toString() ?? "",
  rooms: fields.rooms?.toString() ?? "",
  surface: fields.surface?.toString() ?? "",
  address: fields.address ?? "",
  description: fields.description ?? "",
});

const numberOrNull = (text: string) => {
  const value = Number(text.replace(/[’',\s]/g, "").replace(/\.[–-]$/, ""));
  return text.trim() && Number.isFinite(value) && value > 0 ? value : null;
};

const fromDraft = (draft: Draft): ListingFields => ({
  title: draft.title.trim() || null,
  rent: numberOrNull(draft.rent),
  rooms: numberOrNull(draft.rooms.replace(",", ".")),
  surface: numberOrNull(draft.surface),
  address: draft.address.trim() || null,
  description: draft.description.trim() || null,
});

export default function Preview({ capture, siteName, onCheck }: Props) {
  const [draft, setDraft] = useState<Draft | null>(capture.fields ? toDraft(capture.fields) : null);
  const notes = capture.notes ?? [];

  if (!draft) {
    return (
      <section className="card preview">
        <span className="step-code">READY TO CHECK</span>
        <h2>{siteName} listing</h2>
        <a className="detail-link url" href={capture.pageUrl} rel="noreferrer" target="_blank">{capture.pageUrl}</a>
        <p className="muted">Flatty sends this link. The back-end reads the listing from Flatfox’s public listing data; nothing else from the page is sent.</p>
        <div className="actions"><button className="primary" onClick={() => onCheck()} type="button">Check</button></div>
      </section>
    );
  }

  const set = (key: keyof Draft) => (event: { target: { value: string } }) => setDraft({ ...draft, [key]: event.target.value });
  const fields = fromDraft(draft);
  const empty = !fields.title && !fields.description;

  return (
    <section className="card preview">
      <span className="step-code">READY TO CHECK</span>
      <h2>What Flatty will send</h2>
      <p className="muted">
        Read from the {siteName} page you have open. Correct anything that’s wrong, or cut what you don’t want to send. {siteName}’s
        terms don’t allow automated reading, so Flatty sends this text, never the link.
      </p>
      {notes.map((note) => <p className="note" key={note}>{note}</p>)}
      <form className="fields" onSubmit={(event) => { event.preventDefault(); if (!empty) onCheck(fields); }}>
        <label>Title<input onChange={set("title")} value={draft.title} /></label>
        <div className="field-row">
          <label>Rent (CHF / month)<input inputMode="numeric" onChange={set("rent")} value={draft.rent} /></label>
          <label>Rooms<input inputMode="decimal" onChange={set("rooms")} value={draft.rooms} /></label>
          <label>m²<input inputMode="numeric" onChange={set("surface")} value={draft.surface} /></label>
        </div>
        <label>Address<input onChange={set("address")} value={draft.address} /></label>
        <label>Description<textarea onChange={set("description")} rows={9} value={draft.description} /></label>
        <details className="sent-text">
          <summary>Show the exact text that will be sent</summary>
          <pre>{listingText(fields) || "(nothing yet)"}</pre>
        </details>
        <div className="actions"><button className="primary" disabled={empty} type="submit">Check</button></div>
      </form>
    </section>
  );
}
