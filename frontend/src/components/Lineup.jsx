import { PALETTE } from "../lib/layout";
import Avatar from "./Avatar";

/** The pre-match line-up: who has joined, empty seats, and VS in the middle. */
export default function Lineup({ size, players }) {
  return (
    <div className={`lineup n${size}`}>
      {Array.from({ length: size }, (_, i) => {
        const p = players[i];
        return p ? (
          <div className="slot" key={i}>
            <Avatar name={p.name} size={84} ring={PALETTE[p.seat]} away={p.away} />
            <span>{p.name}</span>
          </div>
        ) : (
          <div className="slot empty" key={i}>
            <span className="avatar ghost" style={{ width: 84, height: 84 }} />
            <span>Waiting…</span>
          </div>
        );
      })}
      <b className="vs">VS</b>
    </div>
  );
}
