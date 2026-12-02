// A failed request, in plain words, with one thing to do about it.
import { BACKENDS } from "../config";
import type { ApiFailure } from "../messages";

const openTab = (url: string) => void chrome.tabs.create({ url });

type Props = { failure: ApiFailure; onRetry: () => void; onDismiss: () => void };

export default function ErrorBox({ failure, onRetry, onDismiss }: Props) {
  const local = failure.base === BACKENDS.local.url;
  const backend = local ? BACKENDS.local : BACKENDS.online;
  let title = "Something went wrong";
  let text = failure.message;
  let command = ""; // shown on its own line in a monospace font, ready to copy
  let action = { label: "Try again", run: onRetry };

  if (failure.kind === "unreachable") {
    title = "Flatty isn't reachable";
    text = local
      ? `Nothing answers at ${failure.base}. Start the back-end in a terminal, in the project folder, then try again:`
      : `The online Flatty at ${failure.base} isn't answering${failure.status ? ` (HTTP ${failure.status})` : ""}. It only runs while the team Mac runs start-online.sh. Try again later, or switch to Local in the settings (⚙).`;
    if (local) command = "cd backend && .venv/bin/uvicorn app.main:app --port 8000";
  } else if (failure.kind === "timeout") {
    title = "Flatty took too long";
    text = local
      ? "The local AI may be busy or still loading its model. Try again in a moment."
      : "The local AI on the team Mac may be busy, and Vercel cuts off requests that take very long. Try again in a moment.";
  } else if (failure.code === "site_locked") {
    title = "Enter the developer password first";
    text = "This Flatty is protected by the team's developer password. Unlock it in the tab that opens, then come back and click “Try again”.";
    action = { label: "Unlock", run: () => openTab(`${failure.base}/__gate?next=/`) };
  } else if (failure.code === "login_required") {
    title = "Please log in";
    text = "Flatty is in a private test, so checking a listing needs a log-in. Log in in the tab that opens, then come back and click “Try again”.";
    action = { label: "Log in", run: () => openTab(backend.webApp) };
  } else if (failure.code === "listing_inactive") {
    title = "No longer available";
    action = { label: "Close", run: onDismiss };
  }

  const secondary = action.run !== onRetry && action.run !== onDismiss;
  return (
    <section className="error-box" role="alert">
      <h2>{title}</h2>
      <p>{text}</p>
      {command && <code className="command">{command}</code>}
      <div className="actions">
        <button className="primary" onClick={action.run} type="button">{action.label}</button>
        {secondary && <button className="secondary" onClick={onRetry} type="button">Try again</button>}
      </div>
    </section>
  );
}
