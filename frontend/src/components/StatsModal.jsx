import { INK } from "../lib/layout";
import Modal from "./Modal";

/** How many times each number was rolled, per player. */
export default function StatsModal({ state, onClose }) {
  return (
    <Modal title="Dice statistics" onClose={onClose} wide>
      <table className="stats">
        <thead>
          <tr><th />{[1, 2, 3, 4, 5, 6].map((n) => <th key={n}>{n}</th>)}<th>Rolls</th></tr>
        </thead>
        <tbody>
          {state.players.map((p, i) => (
            <tr key={i}>
              <th style={{ color: INK[p.seat] }}>{i === state.you ? "You" : p.name}</th>
              {state.stats[i].map((c, n) => <td key={n}>{c}</td>)}
              <td>{state.stats[i].reduce((a, b) => a + b, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Modal>
  );
}
