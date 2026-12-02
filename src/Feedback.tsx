import { useEffect, useRef, useState } from "react";
import { ApiError, sendFeedback, type FeedbackAnswers, type Tester } from "./api";
import Icon from "./Icon";

// The user test's questionnaire (paper, Sections 4.3 and 7.3), in plain language. The item ids are
// the ones backend/app/user_test.py checks and scores; change the wording here, keep the ids.
type Item = { id: string; text: string };
const AGREE: [number, string][] = [[1, "Strongly disagree"], [2, "Disagree"], [3, "Neutral"], [4, "Agree"], [5, "Strongly agree"]];
const ACCURATE: [number, string][] = [[1, "Not accurate at all"], [2, "Mostly not accurate"], [3, "Partly accurate"], [4, "Mostly accurate"], [5, "Completely accurate"]];

const SECTIONS: { title: string; items: Item[] }[] = [
  {
    // System Usability Scale (Brooke, 1996) in plain words; "awkward" for "cumbersome" (Finstad, 2006).
    title: "Using Flatty",
    items: [
      { id: "sus1", text: "I would like to use Flatty often." },
      { id: "sus2", text: "Flatty was more complicated than it needed to be." },
      { id: "sus3", text: "Flatty was easy to use." },
      { id: "sus4", text: "I would need help from a technical person to use Flatty." },
      { id: "sus5", text: "The different parts of Flatty work well together." },
      { id: "sus6", text: "Flatty felt inconsistent: things didn’t always work the same way." },
      { id: "sus7", text: "I think most people would learn to use Flatty very quickly." },
      { id: "sus8", text: "Flatty was awkward to use." },
      { id: "sus9", text: "I felt confident using Flatty." },
      { id: "sus10", text: "I had to learn a lot before I could use Flatty." },
    ],
  },
  {
    // Usefulness, ease of use and intention to use (TAM, Davis 1989), shortened: H3.
    title: "Flatty for your flat search",
    items: [
      { id: "use1", text: "Flatty helped me decide which flats to apply for." },
      { id: "use2", text: "Flatty would save me time when looking for a flat." },
      { id: "ease1", text: "It was easy to find what I was looking for." },
      { id: "ease2", text: "It was clear what to do next on each screen." },
      { id: "intent1", text: "If I were looking for a flat in Bern, I would use Flatty." },
    ],
  },
  {
    // H2: compared between group A (facts shown) and group B (level only).
    title: "The reply estimate",
    items: [
      { id: "trust", text: "I trust Flatty’s guess of whether a landlord will reply to me." },
      { id: "understand", text: "I understand why Flatty said a landlord is likely or unlikely to reply." },
    ],
  },
];
const BASE_ITEMS = SECTIONS.flatMap((section) => section.items);
const EMAIL_CHOICES: { id: string; text: string; options: [string, string][] }[] = [
  { id: "email_send", text: "Would you use this email to contact the landlord?", options: [["yes", "Yes"], ["maybe", "Maybe"], ["no", "No"]] },
  { id: "email_changes", text: "How much would you change before sending it?", options: [["nothing", "Nothing"], ["little", "A little"], ["lot", "A lot"]] },
];
const EMAIL_WRONG = { id: "email_wrong", text: "Did the email say anything wrong or made up?", options: [["yes", "Yes"], ["no", "No"], ["not_sure", "Not sure"]] as [string, string][] };

const EMPTY: FeedbackAnswers = { likert: {}, choices: {}, emailComment: "", comment: "" };

// Unfinished answers survive closing the panel or reloading the page (this browser only).
const draftKey = (tester: Tester | null) => `flatty-feedback-v2-${tester?.id ?? "team"}`;
const loadDraft = (tester: Tester | null): FeedbackAnswers => {
  try {
    const stored = window.localStorage.getItem(draftKey(tester));
    return stored ? { ...EMPTY, ...JSON.parse(stored) } : EMPTY;
  } catch {
    return EMPTY;
  }
};
const storeDraft = (tester: Tester | null, draft: FeedbackAnswers | null) => {
  try {
    if (draft) window.localStorage.setItem(draftKey(tester), JSON.stringify(draft));
    else window.localStorage.removeItem(draftKey(tester));
  } catch {
    // Private window or blocked storage: the answers just aren't kept between visits.
  }
};

type Props = { tester: Tester | null; onClose: () => void };

export default function Feedback({ tester, onClose }: Props) {
  const [draft, setDraft] = useState<FeedbackAnswers>(() => loadDraft(tester));
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  // The email questions count only for testers who let Flatty write an email.
  const wroteEmail = draft.choices.wrote_email === "yes";
  const required = [
    ...BASE_ITEMS.map((item) => Boolean(draft.likert[item.id])),
    Boolean(draft.choices.wrote_email),
    ...(wroteEmail
      ? [...EMAIL_CHOICES.map((item) => Boolean(draft.choices[item.id])), Boolean(draft.likert.email_accuracy), Boolean(draft.choices[EMAIL_WRONG.id])]
      : []),
  ];
  const answered = required.filter(Boolean).length;
  const complete = answered === required.length;

  useEffect(() => {
    const previousFocus = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    heading.current?.focus();
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && closeRef.current();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
      previousFocus?.focus();
    };
  }, []);

  const update = (patch: Partial<FeedbackAnswers>) => {
    setError("");
    setDraft((current) => {
      const next = { ...current, ...patch };
      storeDraft(tester, next);
      return next;
    });
  };
  const setLikert = (id: string, value: number) => update({ likert: { ...draft.likert, [id]: value } });
  const setChoice = (id: string, value: string) => update({ choices: { ...draft.choices, [id]: value } });

  const submit = async () => {
    setSending(true);
    setError("");
    // Only what is asked now: no email answers from someone who didn't write one.
    const likertIds = [...BASE_ITEMS.map((item) => item.id), ...(wroteEmail ? ["email_accuracy"] : [])];
    const choiceIds = ["wrote_email", ...(wroteEmail ? [...EMAIL_CHOICES.map((item) => item.id), EMAIL_WRONG.id] : [])];
    try {
      await sendFeedback({
        likert: Object.fromEntries(likertIds.map((id) => [id, draft.likert[id]])),
        choices: Object.fromEntries(choiceIds.map((id) => [id, draft.choices[id]])),
        emailComment: wroteEmail ? draft.emailComment : "",
        comment: draft.comment,
      });
      storeDraft(tester, null);
      setSent(true);
      heading.current?.focus();
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Couldn’t send your answers. Please try again.");
    } finally {
      setSending(false);
    }
  };

  const scale = (id: string, labels: [number, string][]) => (
    <fieldset className="likert" key={id}>
      <legend>{id === "email_accuracy" ? "How accurate was the email about you and the flat?" : BASE_ITEMS.find((item) => item.id === id)?.text}</legend>
      <div className="likert-scale">
        {labels.map(([value, label]) => (
          <label className={draft.likert[id] === value ? "likert-option chosen" : "likert-option"} key={value}>
            <input checked={draft.likert[id] === value} name={id} onChange={() => setLikert(id, value)} type="radio" value={value} />
            <span aria-hidden="true">{value}</span>
            <span className="sr-only">{label}</span>
          </label>
        ))}
      </div>
      <div aria-hidden="true" className="likert-ends"><span>{labels[0][1]}</span><span>{labels[labels.length - 1][1]}</span></div>
    </fieldset>
  );

  const choice = (id: string, text: string, options: [string, string][]) => (
    <fieldset className="likert" key={id}>
      <legend>{text}</legend>
      <div className="choice-scale" style={{ gridTemplateColumns: `repeat(${options.length}, 1fr)` }}>
        {options.map(([value, label]) => (
          <label className={draft.choices[id] === value ? "likert-option chosen" : "likert-option"} key={value}>
            <input checked={draft.choices[id] === value} name={id} onChange={() => setChoice(id, value)} type="radio" value={value} />
            <span>{label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );

  return (
    <div className="drawer-layer">
      <div aria-hidden="true" className="drawer-backdrop" onClick={onClose} />
      <aside aria-labelledby="feedback-title" aria-modal="true" className="drawer feedback-drawer" role="dialog">
        <header className="drawer-head">
          <div>
            <span className="step-code">{tester ? `TEST SESSION ${tester.id}` : "FEEDBACK"}</span>
            <h2 id="feedback-title" ref={heading} tabIndex={-1}>{sent ? "Thank you!" : "How was Flatty?"}</h2>
          </div>
          <button aria-label="Close" className="drawer-close" onClick={onClose} type="button">
            <Icon name="close" size={20} />
          </button>
        </header>

        {sent ? (
          <>
            <div className="drawer-body">
              <p className="feedback-thanks">
                Your answers are saved{tester ? ` under ${tester.id}` : ""}. They help us improve Flatty and are used anonymously in our project.
              </p>
            </div>
            <footer className="drawer-foot">
              <span className="drawer-status" />
              <button className="primary-button" onClick={onClose} type="button">Close</button>
            </footer>
          </>
        ) : (
          <>
            <div className="drawer-body">
              <p className="drawer-hint">
                About 5 minutes. There are no right or wrong answers, and we only store your answers{tester ? ` under ${tester.id}` : ""}, never your name.
              </p>

              {SECTIONS.map((section) => (
                <section className="drawer-section" key={section.title}>
                  <h3>{section.title}</h3>
                  {section.items.map((item) => scale(item.id, AGREE))}
                </section>
              ))}

              <section className="drawer-section">
                <h3>The email Flatty wrote</h3>
                {choice("wrote_email", "Did you let Flatty write an email?", [["yes", "Yes"], ["no", "No"]])}
                {wroteEmail && (
                  <>
                    {EMAIL_CHOICES.map((item) => choice(item.id, item.text, item.options))}
                    {scale("email_accuracy", ACCURATE)}
                    {choice(EMAIL_WRONG.id, EMAIL_WRONG.text, EMAIL_WRONG.options)}
                    <label className="drawer-label" htmlFor="feedback-email-comment">What would you change in the email? (optional)</label>
                    <textarea
                      className="feedback-comment" id="feedback-email-comment" maxLength={4000} rows={3}
                      value={draft.emailComment} onChange={(event) => update({ emailComment: event.target.value })}
                    />
                  </>
                )}
              </section>

              <section className="drawer-section">
                <h3>Anything else?</h3>
                <label className="drawer-label" htmlFor="feedback-comment">How did you like Flatty? Is there anything else worth mentioning? (optional)</label>
                <textarea
                  className="feedback-comment" id="feedback-comment" maxLength={4000} rows={4}
                  value={draft.comment} onChange={(event) => update({ comment: event.target.value })}
                />
              </section>
              {error && <p className="feedback-error" role="alert">{error}</p>}
            </div>

            <footer className="drawer-foot">
              <span className="drawer-status">{complete ? "All questions answered" : `${answered} of ${required.length} questions answered`}</span>
              <button className="primary-button" disabled={!complete || sending} onClick={submit} type="button">
                {sending ? "Sending…" : "Send answers"} {!sending && <Icon name="arrow" size={17} />}
              </button>
            </footer>
          </>
        )}
      </aside>
    </div>
  );
}
