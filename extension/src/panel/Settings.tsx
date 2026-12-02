// Which Flatty back-end the extension talks to, and whether it answers.
import { BACKENDS, type BackendKey } from "../config";
import type { ApiFailure, Health } from "../messages";

type Props = {
  backend: BackendKey;
  health: Health | ApiFailure | null; // null while checking
  onChange: (backend: BackendKey) => void;
  onRefresh: () => void;
};

export function healthLine(health: Health | ApiFailure | null): string {
  if (!health) return "Checking…";
  if ("kind" in health) {
    if (health.code === "site_locked") return "Reachable, but locked: enter the developer password";
    if (health.kind === "timeout") return "No answer in time";
    return health.kind === "unreachable" ? "Not reachable" : health.message;
  }
  return `Reachable · ${health.listings} listings · local AI ${health.llm.available ? "on" : "off"}`;
}

export default function Settings({ backend, health, onChange, onRefresh }: Props) {
  return (
    <section className="card settings">
      <span className="step-code">SETTINGS</span>
      <fieldset>
        <legend>Flatty back-end</legend>
        {(Object.keys(BACKENDS) as BackendKey[]).map((key) => (
          <label key={key}>
            <input checked={backend === key} name="backend" onChange={() => onChange(key)} type="radio" />
            <span><strong>{BACKENDS[key].label}</strong><small>{BACKENDS[key].url}</small></span>
          </label>
        ))}
      </fieldset>
      <p className="status-line">
        <span className={health && !("kind" in health) ? "dot ok" : "dot"} aria-hidden="true" />
        {healthLine(health)}
        <button className="link-button" onClick={onRefresh} type="button">Check again</button>
      </p>
      <p className="muted small">The extension talks only to this address. Your profile and settings stay in this browser.</p>
    </section>
  );
}
