import { useEffect, useRef, useState } from "react";
import type { Profile } from "./api";
import Icon from "./Icon";
import {
  APARTMENT_TYPES, AREAS, BUDGET_MAX, BUDGET_MIN, CAMPUSES, CAMPUS_GROUPS, COUNTRIES, findCampus, MAIN_LANGUAGES, OTHER_LANGUAGES,
  PRIORITIES, SUPPORT_QUESTIONS,
} from "./options";

type Props = {
  initial: Profile;
  onApply: (profile: Profile) => void;
  onClose: () => void;
  onRestartSetup: () => void;
  /** The "Account" section: who is signed in, or the invitation to create an account. */
  account?: React.ReactNode;
};

const toggled = (values: string[], value: string) =>
  values.includes(value) ? values.filter((item) => item !== value) : [...values, value];

// Edits a copy of the preferences; nothing changes until "Apply changes", so Cancel, Esc and
// clicking outside always leave the search as it was.
export default function PreferencesDrawer({ initial, onApply, onClose, onRestartSetup, account }: Props) {
  const [draft, setDraft] = useState<Profile>(initial);
  const [newArea, setNewArea] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  const changed = JSON.stringify(draft) !== JSON.stringify(initial);
  const update = (patch: Partial<Profile>) => setDraft((current) => ({ ...current, ...patch }));

  useEffect(() => {
    const previousFocus = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // keep the page behind the panel still
    heading.current?.focus();
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && closeRef.current();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
      previousFocus?.focus();
    };
  }, []); // once per opening; the latest onClose is read from the ref

  const extraLanguages = draft.languages.filter((language) => !MAIN_LANGUAGES.includes(language));
  const extraAreas = draft.areas.filter((area) => !AREAS.includes(area));

  const addArea = () => {
    const area = newArea.trim();
    if (area && !draft.areas.includes(area)) update({ areas: [...draft.areas, area] });
    setNewArea("");
  };

  return (
    <div className="drawer-layer">
      <div aria-hidden="true" className="drawer-backdrop" onClick={onClose} />
      <aside aria-labelledby="preferences-title" aria-modal="true" className="drawer" role="dialog">
        <header className="drawer-head">
          <div>
            <span className="step-code">YOUR SEARCH</span>
            <h2 id="preferences-title" ref={heading} tabIndex={-1}>Edit profile</h2>
          </div>
          <button aria-label="Close without saving" className="drawer-close" onClick={onClose} type="button">
            <Icon name="close" size={20} />
          </button>
        </header>

        <div className="drawer-body">
          <section className="drawer-section">
            <h3>Budget</h3>
            <div className="label-row">
              <label htmlFor="drawer-budget">Maximum monthly rent</label>
              <strong>CHF {draft.budget.toLocaleString("de-CH")}</strong>
            </div>
            <input
              className="range-input" id="drawer-budget" max={BUDGET_MAX} min={BUDGET_MIN} step="50" type="range"
              style={{ "--fill": `${((draft.budget - BUDGET_MIN) / (BUDGET_MAX - BUDGET_MIN)) * 100}%` } as React.CSSProperties}
              value={draft.budget} onChange={(event) => update({ budget: Number(event.target.value) })}
            />
            <p className="drawer-hint drawer-hint-gap">Per month, including charges (Nebenkosten).</p>
          </section>

          <section className="drawer-section">
            <h3>Where</h3>
            <div className="chips">
              {[...AREAS, ...extraAreas].map((area) => (
                <button className={draft.areas.includes(area) ? "chip active" : "chip"} key={area} onClick={() => update({ areas: toggled(draft.areas, area) })} type="button">
                  {draft.areas.includes(area) && <Icon name="check" size={14} />}{area}
                </button>
              ))}
            </div>
            <div className="text-input drawer-input">
              <Icon name="map" size={17} />
              <input
                aria-label="Add a town or neighbourhood" onChange={(event) => setNewArea(event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && addArea()} placeholder="Add a town or neighbourhood" value={newArea}
              />
              <button disabled={!newArea.trim()} onClick={addArea} type="button">Add</button>
            </div>
            <label className="drawer-label" htmlFor="drawer-destination">Where you study</label>
            <select className="option-select" id="drawer-destination" onChange={(event) => update({ destination: event.target.value })} value={findCampus(draft.destination).name}>
              {CAMPUS_GROUPS.map((group) => (
                <optgroup key={group} label={group}>
                  {CAMPUSES.filter((campus) => campus.group === group).map((campus) => <option key={campus.name}>{campus.name}</option>)}
                </optgroup>
              ))}
            </select>
          </section>

          <section className="drawer-section">
            <h3>Type of home</h3>
            <div className="chips">
              {APARTMENT_TYPES.map(([type, label, note]) => (
                <button className={draft.apartmentTypes.includes(type) ? "chip active" : "chip"} key={type} onClick={() => update({ apartmentTypes: toggled(draft.apartmentTypes, type) })} title={note} type="button">
                  {draft.apartmentTypes.includes(type) && <Icon name="check" size={14} />}{label}
                </button>
              ))}
            </div>
          </section>

          <section className="drawer-section">
            <h3>Nearby</h3>
            <div className="chips">
              {PRIORITIES.map(([name, icon, note]) => (
                <button className={draft.priorities.includes(name) ? "chip active" : "chip"} key={name} onClick={() => update({ priorities: toggled(draft.priorities, name) })} title={note} type="button">
                  <Icon name={draft.priorities.includes(name) ? "check" : icon} size={14} />{name}
                </button>
              ))}
            </div>
          </section>

          <section className="drawer-section">
            <h3>Languages</h3>
            <div className="chips">
              {[...MAIN_LANGUAGES, ...extraLanguages].map((language) => (
                <button className={draft.languages.includes(language) ? "chip active" : "chip"} key={language} onClick={() => update({ languages: toggled(draft.languages, language) })} type="button">
                  {draft.languages.includes(language) && <Icon name="check" size={14} />}{language}
                </button>
              ))}
            </div>
            <select
              aria-label="Add another language" className="option-select" value=""
              onChange={(event) => event.target.value && update({ languages: [...draft.languages, event.target.value] })}
            >
              <option value="">Add another language…</option>
              {OTHER_LANGUAGES.filter((language) => !draft.languages.includes(language)).map((language) => <option key={language}>{language}</option>)}
            </select>
            <p className="drawer-hint drawer-hint-gap">Flatty uses this for your reply chance, for example when a listing is written in a language you don’t speak.</p>
          </section>

          <section className="drawer-section">
            <h3>About you</h3>
            <label className="drawer-label" htmlFor="drawer-name">Your name</label>
            <div className="text-input drawer-input">
              <Icon name="mail" size={17} />
              <input autoComplete="name" id="drawer-name" maxLength={80} onChange={(event) => update({ name: event.target.value })} placeholder="First and last name" value={draft.name} />
            </div>
            <p className="drawer-hint">Only used to sign your application e-mails.</p>
            <label className="drawer-label" htmlFor="drawer-country">Country</label>
            <select className="option-select" id="drawer-country" onChange={(event) => update({ country: event.target.value })} value={draft.country}>
              {COUNTRIES.map((country) => <option key={country}>{country}</option>)}
            </select>
            <label className="drawer-label" htmlFor="drawer-age">Age (optional)</label>
            <input
              className="drawer-age" id="drawer-age" inputMode="numeric" maxLength={2} placeholder="e.g. 23"
              onChange={(event) => update({ age: event.target.value.replace(/\D/g, "").slice(0, 2) })} value={draft.age ?? ""}
            />
            <label className="drawer-label" htmlFor="drawer-about">A sentence about you (optional)</label>
            <textarea
              className="drawer-about" id="drawer-about" maxLength={300} rows={3}
              onChange={(event) => update({ aboutMe: event.target.value })}
              placeholder="e.g. I study biology in my third semester, I'm tidy and I like cooking."
              value={draft.aboutMe ?? ""}
            />
            <p className="drawer-hint">Landlords like to know who is applying. Flatty’s AI puts this into your application e-mail, in your words.</p>
            <p className="drawer-hint">These answers help Flatty estimate your reply chances and write your application.</p>
            {SUPPORT_QUESTIONS.map(([key, label]) => (
              <div className="drawer-question" key={key}>
                <span>{label}</span>
                <div className="binary-row" role="group" aria-label={label}>
                  {(["yes", "no"] as const).map((answer) => (
                    <button aria-pressed={draft[key] === answer} className={draft[key] === answer ? "binary-choice active" : "binary-choice"} key={answer} onClick={() => update({ [key]: answer })} type="button">
                      {answer === "yes" ? "Yes" : "No"}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </section>

          {account && (
            <section className="drawer-section">
              <h3>Account</h3>
              {account}
            </section>
          )}

          <button className="drawer-restart" onClick={onRestartSetup} type="button">Go through the full setup again instead</button>
        </div>

        <footer className="drawer-foot">
          <span className="drawer-status">{changed ? "Unsaved changes" : "No changes yet"}</span>
          <button className="back-button" onClick={onClose} type="button">Cancel</button>
          <button className="primary-button" disabled={!changed} onClick={() => onApply(draft)} type="button">
            Apply changes <Icon name="arrow" size={17} />
          </button>
        </footer>
      </aside>
    </div>
  );
}
