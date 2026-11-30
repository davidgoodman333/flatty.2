import { useEffect, useRef, useState } from "react";
import { ApiError, sendFeedback, type Tester } from "./api";
import Icon from "./Icon";

// The user test's questionnaire (paper, Sections 4.3 and 7.3). The item ids are the ones
// backend/app/user_test.py scores; change the wording here, keep the ids.
type Item = { id: string; text: string };
const SECTIONS: { title: string; items: Item[] }[] = [
  {
    // System Usability Scale (Brooke, 1996), "this system" replaced by "Flatty".
    title: "Using Flatty",
    items: [
      { id: "sus1", text: "I think that I would like to use Flatty frequently." },
      { id: "sus2", text: "I found Flatty unnecessarily complex." },
      { id: "sus3", text: "I thought Flatty was easy to use." },
      { id: "sus4", text: "I think that I would need the support of a technical person to be able to use Flatty." },
      { id: "sus5", text: "I found the various functions in Flatty were well integrated." },
      { id: "sus6", text: "I thought there was too much inconsistency in Flatty." },
      { id: "sus7", text: "I would imagine that most people would learn to use Flatty very quickly." },
      { id: "sus8", text: "I found Flatty very cumbersome to use." },
      { id: "sus9", text: "I felt very confident using Flatty." },
      { id: "sus10", text: "I needed to learn a lot of things before I could get going with Flatty." },
    ],
  },
  {
    // Technology acceptance (Davis, 1989): usefulness, ease of use, intention to use (H3).
    title: "Flatty for your flat search",
    items: [
      { id: "pu1", text: "Using Flatty would help me decide which flats to apply for." },
      { id: "pu2", text: "Using Flatty would make my flat search more effective." },
      { id: "pu3", text: "I would find Flatty useful in my flat search." },
      { id: "peou1", text: "Learning to use Flatty was easy for me." },
      { id: "peou2", text: "It was easy to get Flatty to do what I wanted." },
      { id: "peou3", text: "I find Flatty easy to use." },
      { id: "bi1", text: "If I were looking for a flat in Bern, I would use Flatty." },
      { id: "bi2", text: "I would recommend Flatty to other international students." },
    ],
  },
  {
    // H2: trust in the reply estimate, compared between group A (facts shown) and B (level only).
    title: "The reply estimate",
    items: [
      { id: "trust", text: "I trust Flatty’s estimate of whether a landlord will reply to me." },
      { id: "understand", text: "I understand why Flatty rated a listing as “reply likely” or “reply unlikely”." },
    ],
  },
];
const ITEMS = SECTIONS.flatMap((section) => section.items);
const SCALE: [number, string][] = [[1, "Strongly disagree"], [2, "Disagree"], [3, "Neutral"], [4, "Agree"], [5, "Strongly agree"]];
// The pain points of Table 1 in the paper.
const PROBLEMS: [string, string][] = [
  ["which_listings", "Knowing which listings are worth applying to"],
  ["why_no_reply", "Understanding why a landlord might not reply"],
  ["scams", "Spotting fake listings and scams"],
  ["writing", "Writing a good application, also in another language"],
  ["many_sites", "Listings being spread over many websites"],
];

type Draft = { likert: Record<string, number>; problems: string[]; comment: string };
const EMPTY: Draft = { likert: {}, problems: [], comment: "" };

// Unfinished answers survive closing the panel or reloading the page (this browser only).
const draftKey = (tester: Tester | null) => `flatty-feedback-${tester?.id ?? "team"}`;
const loadDraft = (tester: Tester | null): Draft => {
  try {
    const stored = window.localStorage.getItem(draftKey(tester));
    return stored ? { ...EMPTY, ...JSON.parse(stored) } : EMPTY;
  } catch {
    return EMPTY;
  }
};
const storeDraft = (tester: Tester | null, draft: Draft | null) => {
  try {
    if (draft) window.localStorage.setItem(draftKey(tester), JSON.stringify(draft));
    else window.localStorage.removeItem(draftKey(tester));
  } catch {
    // Private window or blocked storage: the answers just aren't kept between visits.
  }
};

type Props = { tester: Tester | null; onClose: () => void };

export default function Feedback({ tester, onClose }: Props) {
  const [draft, setDraft] = useState<Draft>(() => loadDraft(tester));
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  const answered = ITEMS.filter((item) => draft.likert[item.id]).length;
  const complete = answered === ITEMS.length;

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

  const update = (patch: Partial<Draft>) => {
    setError("");
    setDraft((current) => {
      const next = { ...current, ...patch };
      storeDraft(tester, next);
      return next;
    });
  };

  const toggleProblem = (key: string) => {
    if (key === "none") {
      update({ problems: draft.problems.includes("none") ? [] : ["none"] });
      return;
    }
    const others = draft.problems.filter((item) => item !== "none");
    update({ problems: others.includes(key) ? others.filter((item) => item !== key) : [...others, key] });
  };

  const submit = async () => {
    setSending(true);
    setError("");
    try {
      await sendFeedback(draft.likert, draft.problems, draft.comment);
      storeDraft(tester, null);
      setSent(true);
      heading.current?.focus();
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Couldn’t send your answers. Is the Flatty back-end running?");
    } finally {
      setSending(false);
    }
  };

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
                  {section.items.map((item) => (
                    <fieldset className="likert" key={item.id}>
                      <legend>{item.text}</legend>
                      <div className="likert-scale">
                        {SCALE.map(([value, label]) => (
                          <label className={draft.likert[item.id] === value ? "likert-option chosen" : "likert-option"} key={value}>
                            <input
                              checked={draft.likert[item.id] === value} name={item.id} type="radio" value={value}
                              onChange={() => update({ likert: { ...draft.likert, [item.id]: value } })}
                            />
                            <span aria-hidden="true">{value}</span>
                            <span className="sr-only">{label}</span>
                          </label>
                        ))}
                      </div>
                      <div aria-hidden="true" className="likert-ends"><span>Strongly disagree</span><span>Strongly agree</span></div>
                    </fieldset>
                  ))}
                </section>
              ))}

              <section className="drawer-section">
                <h3>What Flatty helped with</h3>
                <fieldset className="feedback-problems">
                  <legend>Which of these problems did Flatty help you with? Choose all that apply.</legend>
                  {[...PROBLEMS, ["none", "None of these"] as [string, string]].map(([key, label]) => (
                    <label className="feedback-check" key={key}>
                      <input checked={draft.problems.includes(key)} onChange={() => toggleProblem(key)} type="checkbox" />
                      <span>{label}</span>
                    </label>
                  ))}
                </fieldset>
              </section>

              <section className="drawer-section">
                <h3>Anything else?</h3>
                <label className="drawer-label" htmlFor="feedback-comment">What was confusing, missing or especially helpful? (optional)</label>
                <textarea
                  className="feedback-comment" id="feedback-comment" maxLength={4000} rows={4}
                  value={draft.comment} onChange={(event) => update({ comment: event.target.value })}
                />
              </section>
              {error && <p className="feedback-error" role="alert">{error}</p>}
            </div>

            <footer className="drawer-foot">
              <span className="drawer-status">{complete ? "All statements answered" : `${answered} of ${ITEMS.length} statements answered`}</span>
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
