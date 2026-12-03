// "How Flatty uses your data" (user test T08 asked for a data-protection notice and a consent tick).
// Shown in the setup next to the consent tick and on the How-it-works page. Every point here must stay
// true to the code: profiles are stored only for accounts (backend/app/accounts.py, db.py `users`); the
// matching, e-mail and link routes don't store what they receive (backend/app/main.py); the AI runs
// through Ollama on the team's computer (backend/app/config.py OLLAMA_URL); contact details stay in the
// browser (src/App.tsx CONTACT_KEY); the online site is forwarded by Vercel (vercel/vercel.json).
const DATA_POINTS = [
  "Your answers (languages, budget, where you study, your situation, name, age and a sentence about you) are used only to sort listings, estimate your reply chance and write your application e-mails.",
  "Without an account they stay in this browser tab until you close it. They are sent to Flatty with each search or e-mail draft, but Flatty doesn’t store them.",
  "With an account, Flatty stores your e-mail address, profile, filters and saved homes until you delete the account under “Edit profile”.",
  "The AI that reads listings and writes your e-mail, and the model that translates descriptions, run on a computer the Flatty team runs. The online site reaches that computer through the hosting service Vercel.",
  "The phone number and e-mail you add to an application stay in your browser. Flatty never receives them.",
  "The Feedback questionnaire doesn’t ask for your name.",
];

export default function DataNotice({ className = "data-notice" }: { className?: string }) {
  return (
    <ul className={className}>
      {DATA_POINTS.map((point) => <li key={point}>{point}</li>)}
    </ul>
  );
}
