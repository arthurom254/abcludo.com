import { AVATAR, INK, LABEL, REACT } from "../lib/layout";
import Avatar from "./Avatar";
import Emoji from "./Emoji";

const at = ([x, y]) => ({ left: `${(x / 150) * 100}%`, top: `${(y / 150) * 100}%` });

/** Everything that belongs to a player, drawn inside the board: name and progress, avatar, speech bubble and the reactions they sent (only receivers get them). */
export default function SeatOverlay({ players, you, bubbles, reactions }) {
  return (
    <div className="seats">
      {players.map((p, i) => (
        <div key={i}>
          <span className="seatname" style={{ ...at(LABEL[p.seat]), color: INK[p.seat] }}>
            {i === you ? "You" : p.name} ({p.pct}%)
          </span>
          <span className="seatavatar" style={at(AVATAR[p.seat])}>
            <Avatar name={p.name} size="100%" ring="#fff" away={p.away} />
          </span>
          {bubbles[i] && (
            <span key={bubbles[i].id} className="bubble" style={{ ...at(AVATAR[p.seat]), "--tail": p.seat === 1 || p.seat === 2 ? "left" : "right" }}>
              {bubbles[i].text}
            </span>
          )}
          {reactions.filter((r) => r.from === i).map((r) => (
            <span key={r.id} className="reaction" style={at(REACT[p.seat])}>
              <Emoji code={r.code} size={44} />
            </span>
          ))}
        </div>
      ))}
    </div>
  );
}
