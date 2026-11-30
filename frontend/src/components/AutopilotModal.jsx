import { useState } from "react";
import { DEFAULT_RULES, RULE_INFO } from "../lib/autopilot";
import { update, useSettings } from "../lib/settings";
import Button from "./Button";
import Modal from "./Modal";

/** Write the rules for your own bot. It runs in this browser tab only, so keep the game open while you are busy. */
export default function AutopilotModal({ onClose }) {
  const { autopilot, rules } = useSettings();
  const [json, setJson] = useState(null); // null shows the current rules; text once edited
  const [bad, setBad] = useState(false);
  const setWeight = (id, weight) => update({ rules: rules.map((r) => (r.id === id ? { ...r, weight } : r)) });
  const load = () => {
    try {
      const parsed = JSON.parse(json ?? JSON.stringify(rules));
      if (!Array.isArray(parsed) || parsed.some((r) => !(r.id in RULE_INFO))) throw new Error();
      update({ rules: parsed.map((r) => ({ id: r.id, weight: Number(r.weight) || 0 })) });
      setBad(false);
      setJson(null);
    } catch {
      setBad(true);
    }
  };
  return (
    <Modal title="My bot" onClose={onClose} wide>
      <label className="check big"><input type="checkbox" checked={autopilot} onChange={(e) => update({ autopilot: e.target.checked })} /> Play my turns for me</label>
      <p className="hint">Each legal move is scored with the weights below and the best one is played. Higher means more wanted, negative means avoid.</p>
      <ul className="rules">
        {rules.map((r) => (
          <li key={r.id}>
            <span>{RULE_INFO[r.id]}</span>
            <input type="range" min="-100" max="100" value={r.weight} onChange={(e) => setWeight(r.id, +e.target.value)} />
            <output>{r.weight}</output>
          </li>
        ))}
      </ul>
      <textarea rows="3" placeholder="Paste rules as JSON to import" value={json ?? JSON.stringify(rules)} onChange={(e) => setJson(e.target.value)} />
      {bad && <p className="error">Those rules are not valid.</p>}
      <div className="row">
        <Button variant="ghost" onClick={load}>Import</Button>
        <Button variant="ghost" onClick={() => (update({ rules: DEFAULT_RULES }), setJson(null))}>Reset</Button>
        <Button onClick={onClose}>Done</Button>
      </div>
    </Modal>
  );
}
