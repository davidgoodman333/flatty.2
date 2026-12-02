// A short setup for students without a Flatty profile. Kept in chrome.storage.local (this browser only,
// never synced) and sent with each request, like the web app does; the back-end doesn't store it
// without an account. The questions and options are the web app's (src/App.tsx, src/options.ts).
import { useState } from "react";
import type { Profile } from "../../../src/api";
import { BUDGET_MAX, BUDGET_MIN, CAMPUS_GROUPS, CAMPUSES, COUNTRIES, MAIN_LANGUAGES, OTHER_LANGUAGES, SUPPORT_QUESTIONS } from "../../../src/options";

type Answer = "yes" | "no" | "";
type SupportKey = (typeof SUPPORT_QUESTIONS)[number][0];

// The web app's wording for the five yes/no questions.
const QUESTION: Record<SupportKey, string> = {
  hasGuarantor: "Do you have a guarantor who lives in Switzerland?",
  hasViewingPerson: "Can someone attend accommodation viewings for you?",
  hasSwissNumber: "Do you have a Swiss phone number?",
  hasSwissBank: "Do you have a Swiss bank account?",
  hasResidencePermit: "Do you have a residence permit?",
};

type Props = { initial: Profile | null; onSave: (profile: Profile) => void; onCancel?: () => void };

export default function ProfileSetup({ initial, onSave, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [languages, setLanguages] = useState<string[]>(initial?.languages ?? []);
  const [budget, setBudget] = useState(initial?.budget ?? 1200);
  const [destination, setDestination] = useState(initial?.destination ?? "");
  const [country, setCountry] = useState(initial?.country ?? "");
  const [answers, setAnswers] = useState<Record<SupportKey, Answer>>(() => {
    const start = {} as Record<SupportKey, Answer>;
    for (const [key] of SUPPORT_QUESTIONS) start[key] = (initial?.[key] as Answer | undefined) ?? "";
    return start;
  });

  const toggleLanguage = (language: string) =>
    setLanguages(languages.includes(language) ? languages.filter((item) => item !== language) : [...languages, language]);
  const ready = languages.length > 0 && destination !== "";

  const save = () => {
    // Exactly the fields of Profile (src/api.ts). Areas, priorities and types aren't asked here.
    const profile: Profile = {
      name: name.trim(),
      languages,
      budget,
      areas: [],
      destination,
      priorities: [],
      country,
      hasGuarantor: answers.hasGuarantor,
      hasViewingPerson: answers.hasViewingPerson,
      hasSwissNumber: answers.hasSwissNumber,
      hasSwissBank: answers.hasSwissBank,
      hasResidencePermit: answers.hasResidencePermit,
      apartmentTypes: [],
    };
    onSave(profile);
  };

  return (
    <section className="card setup">
      <span className="step-code">YOUR PROFILE</span>
      <h2>Tell Flatty about you</h2>
      <p className="muted">Flatty uses this to estimate whether a landlord replies to you and to write your e-mail. It stays in this browser.</p>

      <div className="fields">
        <label>Your name<input autoComplete="name" maxLength={80} onChange={(event) => setName(event.target.value)} placeholder="First and last name" value={name} /></label>

        <div className="question">
          <span className="question-label">Which languages do you speak?</span>
          <div className="chips">
            {[...MAIN_LANGUAGES, ...languages.filter((language) => !MAIN_LANGUAGES.includes(language))].map((language) => (
              <button aria-pressed={languages.includes(language)} className={languages.includes(language) ? "chip active" : "chip"} key={language} onClick={() => toggleLanguage(language)} type="button">
                {languages.includes(language) ? "✓ " : ""}{language}
              </button>
            ))}
          </div>
          <select aria-label="Add another language" onChange={(event) => event.target.value && setLanguages([...languages, event.target.value])} value="">
            <option value="">Other languages…</option>
            {OTHER_LANGUAGES.filter((language) => !languages.includes(language)).map((language) => <option key={language}>{language}</option>)}
          </select>
        </div>

        <label>
          <span className="label-row">Maximum monthly rent<strong>CHF {budget.toLocaleString("de-CH")}</strong></span>
          <input max={BUDGET_MAX} min={BUDGET_MIN} onChange={(event) => setBudget(Number(event.target.value))} step={50} type="range" value={budget} />
        </label>

        <label>Where do you study?
          <select onChange={(event) => setDestination(event.target.value)} value={destination}>
            <option disabled value="">Choose your campus…</option>
            {CAMPUS_GROUPS.map((group) => (
              <optgroup key={group} label={group}>
                {CAMPUSES.filter((campus) => campus.group === group).map((campus) => <option key={campus.name}>{campus.name}</option>)}
              </optgroup>
            ))}
          </select>
        </label>

        <label>Where are you from?
          <select onChange={(event) => setCountry(event.target.value)} value={country}>
            <option disabled value="">Choose your country…</option>
            {COUNTRIES.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>

        {SUPPORT_QUESTIONS.map(([key]) => (
          <div className="question" key={key}>
            <span className="question-label">{QUESTION[key]}</span>
            <div className="binary-row">
              {(["yes", "no"] as const).map((value) => (
                <button aria-pressed={answers[key] === value} className={answers[key] === value ? "chip active" : "chip"} key={value}
                  onClick={() => setAnswers({ ...answers, [key]: value })} type="button">
                  {value === "yes" ? "Yes" : "No"}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      {!ready && <p className="note">Choose at least one language and where you study.</p>}
      <div className="actions">
        <button className="primary" disabled={!ready} onClick={save} type="button">Save profile</button>
        {onCancel && <button className="secondary" onClick={onCancel} type="button">Cancel</button>}
      </div>
    </section>
  );
}
